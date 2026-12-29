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
