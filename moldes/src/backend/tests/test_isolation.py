"""Gate: one tenant never reads, changes or deletes data of another.

Each layer is proven alone: the API tests also run as the table owner, who is exempt from
row-level security, and the database tests run queries without any application filter.
"""

import pytest
from django.apps import apps
from django.db import ProgrammingError, connection, transaction

from audit.models import AuditEvent
from organizations.models import Invitation, Membership, Organization
from shared.database import application_role_is_restricted, set_access_context


@pytest.fixture(params=["both_layers", "application_only"])
def layers(request):
    request.getfixturevalue("db" if request.param == "both_layers" else "owner_role")
    assert application_role_is_restricted() == (request.param == "both_layers")


@pytest.fixture
def blue(sign_in):
    ana = sign_in("ana@blue.example")
    ana.organization_id = ana.create_organization("Azul")
    return ana


@pytest.fixture
def green(sign_in):
    bia = sign_in("bia@green.example")
    bia.organization_id = bia.create_organization("Verde")
    return bia


class TestThroughTheApi:
    @pytest.fixture(autouse=True)
    def setup(self, layers, blue, green):
        self.blue, self.green = blue, green
        self.target = green.members()["bia@green.example"]["id"]

    def test_cannot_read(self):
        assert set(self.blue.members()) == {"ana@blue.example"}
        events = self.blue.call("GET", "/audit-events").json()["items"]
        assert {e["actor_email"] for e in events} == {"ana@blue.example"}
        organizations = self.blue.call("GET", "/me").json()["organizations"]
        assert [o["name"] for o in organizations] == ["Azul"]

    def test_cannot_change(self):
        response = self.blue.call("PATCH", f"/members/{self.target}", {"role": "member"})
        assert response.status_code == 404
        assert self.green.members()["bia@green.example"]["role"] == "owner"

    def test_cannot_delete(self):
        assert self.blue.call("DELETE", f"/members/{self.target}").status_code == 404
        assert "bia@green.example" in self.green.members()

    def test_cannot_see_or_revoke_invitations(self):
        created = self.green.call(
            "POST", "/invitations", {"email": "new@green.example", "role": "member"}
        ).json()
        assert self.blue.call("GET", "/invitations").json() == []
        assert self.blue.call("DELETE", f"/invitations/{created['id']}").status_code == 404
        assert len(self.green.call("GET", "/invitations").json()) == 1

    def test_cannot_activate(self):
        path = f"/organizations/{self.green.organization_id}/activate"
        assert self.blue.call("POST", path).status_code == 404
        assert set(self.blue.members()) == {"ana@blue.example"}

    def test_forged_session_organization_is_refused(self):
        session = self.blue.client.session
        session["organization_id"] = str(self.green.organization_id)
        session.save()
        response = self.blue.call("GET", "/members")
        assert response.status_code == 403
        assert response.json()["code"] == "organization_required"


@pytest.mark.django_db
class TestDatabaseWithoutApplicationFilters:
    @pytest.fixture(autouse=True)
    def setup(self, blue, green):
        self.blue, self.green = blue, green
        green.call("POST", "/invitations", {"email": "new@green.example", "role": "member"})
        set_access_context(blue.user.id, blue.organization_id)

    def test_cannot_read(self):
        for model in (Membership, AuditEvent):
            assert {row.organization_id for row in model.objects.all()} == {
                self.blue.organization_id
            }
        assert not Invitation.objects.exists()
        assert [o.name for o in Organization.objects.all()] == ["Azul"]

    def test_cannot_change_or_delete(self):
        others = Membership.objects.filter(user=self.green.user)
        assert others.update(role="member") == 0
        assert others._raw_delete("default") == 0
        assert Invitation.objects.all()._raw_delete("default") == 0
        assert Organization.objects.filter(name="Verde").update(name="x") == 0

    def test_cannot_write_into_another_organization(self):
        with pytest.raises(ProgrammingError, match="row-level security"), transaction.atomic():
            Membership.objects.create(
                organization_id=self.green.organization_id, user=self.blue.user, role="owner"
            )
        with pytest.raises(ProgrammingError, match="row-level security"), transaction.atomic():
            Membership.objects.filter(user=self.blue.user).update(
                organization_id=self.green.organization_id
            )

    def test_nothing_is_visible_without_context(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('app.user_id', '', true)")
            cursor.execute("SELECT set_config('app.organization_id', '', true)")
        for model in (Membership, AuditEvent, Invitation, Organization):
            assert not model.objects.exists(), model

    def test_audit_events_cannot_be_rewritten(self):
        for statement in (
            "UPDATE audit_auditevent SET action = 'x'",
            "DELETE FROM audit_auditevent",
            "TRUNCATE audit_auditevent",
        ):
            with (
                pytest.raises(ProgrammingError, match="permission denied"),
                transaction.atomic(),
                connection.cursor() as cursor,
            ):
                cursor.execute(statement)


@pytest.mark.django_db
def test_every_tenant_table_has_row_security():
    """A new model with a foreign key to Organization fails here until it is isolated."""
    tables = {Organization._meta.db_table} | {
        model._meta.db_table
        for model in apps.get_models(include_auto_created=True)
        if any(field.related_model is Organization for field in model._meta.concrete_fields)
    }
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_policy p ON p.polrelid = c.oid"
            " WHERE c.relrowsecurity AND p.polname = 'tenant_isolation'"
        )
        protected = {name for (name,) in cursor.fetchall()}
    assert tables == protected
    assert len(tables) >= 4


@pytest.fixture
def real_connection(django_db_setup, django_db_blocker):
    """Outside the usual test transaction, to observe what a reused connection keeps."""
    with django_db_blocker.unblock():
        connection.close()
        yield connection
        connection.close()


def test_context_ends_with_the_transaction(real_connection):
    user_id = organization_id = "11111111-1111-1111-1111-111111111111"
    query = (
        "SELECT pg_backend_pid(), current_setting('app.user_id', true),"
        " current_setting('app.organization_id', true)"
    )
    with real_connection.cursor() as cursor:
        with transaction.atomic():
            set_access_context(user_id, organization_id)
            cursor.execute(query)
            pid, *context = cursor.fetchone()
            assert context == [user_id, organization_id]
        cursor.execute(query)
        assert cursor.fetchone() == (pid, "", "")


def test_context_is_refused_outside_a_transaction(real_connection):
    with pytest.raises(RuntimeError):
        set_access_context("11111111-1111-1111-1111-111111111111", None)
