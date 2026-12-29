from uuid import uuid4

import pytest

from organizations.domain import (
    Actor,
    Member,
    Role,
    ensure_can_assign,
    ensure_can_change_role,
    ensure_can_manage,
    ensure_can_remove,
)
from shared.errors import ConflictError, ForbiddenError


def actor(role: Role) -> Actor:
    return Actor(uuid4(), uuid4(), role)


def member(role: Role) -> Member:
    return Member(uuid4(), uuid4(), "someone@example.com", role)


def test_members_cannot_manage():
    with pytest.raises(ForbiddenError):
        ensure_can_manage(actor(Role.MEMBER))
    ensure_can_manage(actor(Role.ADMIN))


def test_admin_cannot_create_change_or_remove_owners():
    admin = actor(Role.ADMIN)
    with pytest.raises(ForbiddenError):
        ensure_can_assign(admin, Role.OWNER)
    with pytest.raises(ForbiddenError):
        ensure_can_change_role(admin, member(Role.MEMBER), Role.OWNER, owners=2)
    with pytest.raises(ForbiddenError):
        ensure_can_change_role(admin, member(Role.OWNER), Role.MEMBER, owners=2)
    with pytest.raises(ForbiddenError):
        ensure_can_remove(admin, member(Role.OWNER), owners=2)


def test_last_owner_stays():
    owner = actor(Role.OWNER)
    last = Member(uuid4(), owner.user_id, "owner@example.com", Role.OWNER)
    with pytest.raises(ConflictError):
        ensure_can_change_role(owner, last, Role.ADMIN, owners=1)
    with pytest.raises(ConflictError):
        ensure_can_remove(owner, last, owners=1)
    ensure_can_change_role(owner, last, Role.OWNER, owners=1)
    ensure_can_remove(owner, last, owners=2)


def test_member_can_only_remove_themselves():
    person = actor(Role.MEMBER)
    ensure_can_remove(person, Member(uuid4(), person.user_id, "me@example.com", Role.MEMBER), 1)
    with pytest.raises(ForbiddenError):
        ensure_can_remove(person, member(Role.MEMBER), owners=1)


@pytest.mark.parametrize(
    ("role", "assigned", "code", "message"),
    [
        (Role.MEMBER, Role.MEMBER, "forbidden", "Só administradores podem fazer isso."),
        (Role.ADMIN, Role.OWNER, "owner_required", "Só um proprietário pode fazer isso."),
    ],
)
def test_refusal_says_why(role: Role, assigned: Role, code: str, message: str) -> None:
    with pytest.raises(ForbiddenError) as refusal:
        ensure_can_assign(actor(role), assigned)
    assert (refusal.value.code, refusal.value.message) == (code, message)


def test_last_owner_refusal_says_why() -> None:
    owner = actor(Role.OWNER)
    last = Member(uuid4(), owner.user_id, "owner@example.com", Role.OWNER)
    with pytest.raises(ConflictError) as refusal:
        ensure_can_remove(owner, last, owners=1)
    assert refusal.value.code == "last_owner"
    assert refusal.value.message == "A organização precisa de ao menos um proprietário."
