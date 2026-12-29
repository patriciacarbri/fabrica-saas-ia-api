"""Permission rules that must hold for any combination of people, roles and owners."""

from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from organizations.domain import (
    Actor,
    Member,
    Role,
    ensure_can_assign,
    ensure_can_change_role,
    ensure_can_remove,
)
from shared.errors import ConflictError, DomainError, ForbiddenError

RANK = {Role.MEMBER: 0, Role.ADMIN: 1, Role.OWNER: 2}
ROLES = st.sampled_from(Role)
ACTORS = st.builds(Actor, st.uuids(), st.uuids(), ROLES)
MEMBERS = st.builds(Member, st.uuids(), st.uuids(), st.emails(), ROLES)
OWNERS = st.integers(min_value=1, max_value=5)


@given(ACTORS, MEMBERS, ROLES, OWNERS)
def test_nobody_grants_or_touches_a_role_above_their_own(
    actor: Actor, member: Member, new_role: Role, owners: int
) -> None:
    if RANK[actor.role] < max(RANK[member.role], RANK[new_role], RANK[Role.ADMIN]):
        with pytest.raises(ForbiddenError):
            ensure_can_change_role(actor, member, new_role, owners)


@given(ACTORS, MEMBERS, ROLES, st.uuids())
def test_an_organization_never_loses_its_last_owner(
    actor: Actor, member: Member, new_role: Role, same: UUID
) -> None:
    last = Member(member.id, same, member.email, Role.OWNER)
    owner = Actor(actor.organization_id, same, Role.OWNER)
    with pytest.raises(ConflictError):
        ensure_can_remove(owner, last, owners=1)
    if new_role is not Role.OWNER:
        with pytest.raises(ConflictError):
            ensure_can_change_role(owner, last, new_role, owners=1)


@given(ACTORS, MEMBERS, OWNERS)
def test_removing_another_person_requires_being_able_to_assign_their_role(
    actor: Actor, member: Member, owners: int
) -> None:
    if member.user_id == actor.user_id:
        return
    try:
        ensure_can_remove(actor, member, owners)
    except DomainError:
        return
    ensure_can_assign(actor, member.role)
