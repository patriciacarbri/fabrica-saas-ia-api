"""Rules about who may do what inside an organization. No framework imports."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from shared.errors import ConflictError, ForbiddenError

INVITATION_LIFETIME = timedelta(days=3)


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


@dataclass(frozen=True)
class Actor:
    """An authenticated person acting inside one organization."""

    user_id: UUID
    organization_id: UUID
    role: Role


@dataclass(frozen=True)
class OrganizationSummary:
    id: UUID
    name: str
    role: Role


@dataclass(frozen=True)
class Member:
    id: UUID
    user_id: UUID
    email: str
    role: Role


@dataclass(frozen=True)
class Invitation:
    id: UUID
    email: str
    role: Role
    expires_at: datetime


def ensure_can_manage(actor: Actor) -> None:
    if actor.role not in (Role.OWNER, Role.ADMIN):
        raise ForbiddenError("forbidden", "Só administradores podem fazer isso.")


def ensure_can_assign(actor: Actor, role: Role) -> None:
    ensure_can_manage(actor)
    if role is Role.OWNER and actor.role is not Role.OWNER:
        raise ForbiddenError("owner_required", "Só um proprietário pode fazer isso.")


def ensure_can_change_role(actor: Actor, member: Member, new_role: Role, owners: int) -> None:
    ensure_can_assign(actor, member.role)
    ensure_can_assign(actor, new_role)
    if new_role is not Role.OWNER:
        _ensure_owner_remains(member, owners)


def ensure_can_remove(actor: Actor, member: Member, owners: int) -> None:
    leaving = member.user_id == actor.user_id
    if not leaving:
        ensure_can_assign(actor, member.role)
    _ensure_owner_remains(member, owners)


def _ensure_owner_remains(member: Member, owners: int) -> None:
    if member.role is Role.OWNER and owners <= 1:
        raise ConflictError("last_owner", "A organização precisa de ao menos um proprietário.")
