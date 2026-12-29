from datetime import timedelta

import pytest
from django.utils import timezone

from audit.log import DatabaseAuditLog
from organizations.models import Invitation
from shared.database import set_access_context
from shared.errors import ConflictError
from tests.conftest import last_token

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana(sign_in):
    person = sign_in("ana@example.com")
    person.organization_id = person.create_organization("Azul")
    return person


def test_a_person_without_organization_must_choose_one(sign_in):
    bia = sign_in("bia@example.com")
    assert bia.call("GET", "/me").json()["organizations"] == []
    response = bia.call("GET", "/members")
    assert response.status_code == 403
    assert response.json()["code"] == "organization_required"


def test_creator_becomes_owner_and_organization_becomes_active(ana):
    profile = ana.call("GET", "/me").json()
    assert profile["active_organization_id"] == str(ana.organization_id)
    assert ana.members()["ana@example.com"]["role"] == "owner"


@pytest.mark.parametrize("name", ["", "   ", "x" * 121])
def test_invalid_organization_name_is_refused(ana, name):
    response = ana.call("POST", "/organizations", {"name": name})
    assert response.status_code == 422
    assert response.json()["fields"] == ["body.payload.name"]


def test_switching_organization_changes_what_is_visible(ana, sign_in, join):
    bia = sign_in("bia@example.com")
    bia.create_organization("Verde")
    join(bia, ana, "member")
    assert set(ana.members()) == {"ana@example.com", "bia@example.com"}
    assert ana.call("POST", f"/organizations/{ana.organization_id}/activate").status_code == 204
    assert set(ana.members()) == {"ana@example.com"}


def test_new_login_enters_the_only_organization(ana):
    ana.client.logout()
    ana.client.force_login(ana.user)
    assert ana.call("GET", "/me").json()["active_organization_id"] == str(ana.organization_id)
    assert set(ana.members()) == {"ana@example.com"}


def test_new_login_asks_when_there_are_several(ana):
    ana.create_organization("Roxa")
    ana.client.logout()
    ana.client.force_login(ana.user)
    assert ana.call("GET", "/me").json()["active_organization_id"] is None
    assert ana.call("GET", "/members").status_code == 403


def test_removal_never_falls_back_to_another_organization(ana, sign_in, join):
    bia = sign_in("bia@example.com")
    bia.create_organization("Verde")
    join(ana, bia, "member")
    ana.call("DELETE", f"/members/{ana.members()['bia@example.com']['id']}")
    assert bia.call("GET", "/members").status_code == 403


def test_roles_are_enforced(ana, sign_in, join):
    bia = sign_in("bia@example.com")
    join(ana, bia, "member")
    owner_id = ana.members()["ana@example.com"]["id"]
    invitation = {"email": "caio@example.com", "role": "member"}
    for method, path, data in (
        ("GET", "/audit-events", None),
        ("GET", "/invitations", None),
        ("POST", "/invitations", invitation),
        ("PATCH", f"/members/{owner_id}", {"role": "member"}),
        ("DELETE", f"/members/{owner_id}", None),
    ):
        assert bia.call(method, path, data).status_code == 403, (method, path)


def test_admin_cannot_promote_to_owner(ana, sign_in, join):
    bia = sign_in("bia@example.com")
    join(ana, bia, "admin")
    own_id = bia.members()["bia@example.com"]["id"]
    assert bia.call("PATCH", f"/members/{own_id}", {"role": "owner"}).status_code == 403
    invitation = {"email": "caio@example.com", "role": "owner"}
    assert bia.call("POST", "/invitations", invitation).status_code == 403


def test_last_owner_cannot_leave(ana):
    own_id = ana.members()["ana@example.com"]["id"]
    response = ana.call("DELETE", f"/members/{own_id}")
    assert response.status_code == 409
    assert response.json()["code"] == "last_owner"


def test_removed_person_loses_access_immediately(ana, sign_in, join):
    bia = sign_in("bia@example.com")
    join(ana, bia, "member")
    assert bia.call("GET", "/members").status_code == 200
    assert (
        ana.call("DELETE", f"/members/{ana.members()['bia@example.com']['id']}").status_code == 204
    )
    assert bia.call("GET", "/members").status_code == 403


def test_actions_are_audited(ana, sign_in, join):
    bia = sign_in("bia@example.com")
    join(ana, bia, "member")
    member_id = ana.members()["bia@example.com"]["id"]
    ana.call("PATCH", f"/members/{member_id}", {"role": "admin"})
    ana.call("DELETE", f"/members/{member_id}")
    events = ana.call("GET", "/audit-events").json()
    assert events["count"] == 5
    assert sorted(e["action"] for e in events["items"]) == [
        "invitation.accepted",
        "invitation.created",
        "member.removed",
        "member.role_changed",
        "organization.created",
    ]
    changed = next(e for e in events["items"] if e["action"] == "member.role_changed")
    assert changed["details"] == {"from": "member", "to": "admin"}
    assert changed["actor_email"] == "ana@example.com"


def test_a_refused_operation_leaves_nothing_behind(ana, monkeypatch):
    """Ninja answers errors without raising, so partial work must be rolled back explicitly."""

    def refuse(*_args, **_kwargs):
        raise ConflictError("refused", "Recusado.")

    monkeypatch.setattr(DatabaseAuditLog, "record", refuse)
    invitation = {"email": "caio@example.com", "role": "member"}
    assert ana.call("POST", "/invitations", invitation).status_code == 409
    assert ana.call("GET", "/invitations").json() == []


class TestInvitations:
    @pytest.fixture(autouse=True)
    def setup(self, ana, mailoutbox, django_capture_on_commit_callbacks):
        self.ana, self.mailbox = ana, mailoutbox
        self.capture = django_capture_on_commit_callbacks

    def invite(self, email: str) -> str:
        with self.capture(execute=True):
            response = self.ana.call("POST", "/invitations", {"email": email, "role": "member"})
        assert response.status_code == 201
        assert self.mailbox[-1].to == [email.lower()]
        return last_token(self.mailbox)

    def accept(self, person, token: str) -> int:
        return person.call("POST", "/invitations/accept", {"token": token}).status_code

    def test_email_case_does_not_matter(self, sign_in):
        token = self.invite("Bia@Example.com")
        assert self.accept(sign_in("bia@example.com"), token) == 204

    def test_only_the_invited_email_can_accept(self, sign_in):
        token = self.invite("bia@example.com")
        assert self.accept(sign_in("caio@example.com"), token) == 404

    def test_unverified_email_cannot_accept(self, sign_in):
        token = self.invite("bia@example.com")
        bia = sign_in("bia@example.com")
        bia.user.emailaddress_set.update(verified=False)
        assert self.accept(bia, token) == 404

    def test_cannot_be_used_twice_even_after_removal(self, sign_in):
        bia = sign_in("bia@example.com")
        token = self.invite("bia@example.com")
        assert self.accept(bia, token) == 204
        self.ana.call("DELETE", f"/members/{self.ana.members()['bia@example.com']['id']}")
        assert self.accept(bia, token) == 404

    def test_revoked_replaced_or_expired_is_refused(self, sign_in):
        bia = sign_in("bia@example.com")
        replaced = self.invite("bia@example.com")
        revoked = self.invite("bia@example.com")
        pending = self.ana.call("GET", "/invitations").json()
        assert len(pending) == 1
        assert self.ana.call("DELETE", f"/invitations/{pending[0]['id']}").status_code == 204
        expired = self.invite("bia@example.com")
        set_access_context(self.ana.user.id, self.ana.organization_id)
        Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        for token in (replaced, revoked, expired, "forged", ""):
            assert self.accept(bia, token) == 404

    def test_existing_member_is_not_invited(self):
        response = self.ana.call(
            "POST", "/invitations", {"email": "ana@example.com", "role": "member"}
        )
        assert response.status_code == 409
