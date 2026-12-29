"""Use cases and the ports they need. Adapters provide the implementations."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from organizations.domain import (
    INVITATION_LIFETIME,
    Actor,
    Invitation,
    Member,
    OrganizationSummary,
    Role,
    ensure_can_assign,
    ensure_can_change_role,
    ensure_can_manage,
    ensure_can_remove,
)
from shared.errors import ConflictError, NotFoundError


class OrganizationRepository(Protocol):
    def create(self, name: str, owner_id: UUID) -> OrganizationSummary: ...
    def list_for_user(self, user_id: UUID) -> list[OrganizationSummary]: ...


class MemberRepository(Protocol):
    def list(self, organization_id: UUID) -> list[Member]: ...
    def get(self, organization_id: UUID, member_id: UUID) -> Member | None: ...
    def find_by_email(self, organization_id: UUID, email: str) -> Member | None: ...
    def lock_and_count_owners(self, organization_id: UUID) -> int: ...
    def add(self, organization_id: UUID, user_id: UUID, role: Role) -> None: ...
    def set_role(self, organization_id: UUID, member_id: UUID, role: Role) -> None: ...
    def remove(self, organization_id: UUID, member_id: UUID) -> None: ...


class InvitationRepository(Protocol):
    def list_pending(self, organization_id: UUID) -> list[Invitation]: ...
    def replace_pending(
        self, organization_id: UUID, email: str, role: Role, expires_at: datetime
    ) -> Invitation: ...
    def lock_pending(self, organization_id: UUID, invitation_id: UUID) -> Invitation | None: ...
    def mark_accepted(self, organization_id: UUID, invitation_id: UUID, at: datetime) -> None: ...
    def delete_pending(self, organization_id: UUID, invitation_id: UUID) -> bool: ...


class AuditLog(Protocol):
    def record(
        self,
        organization_id: UUID,
        actor_id: UUID,
        action: str,
        target_id: UUID,
        details: dict[str, str] | None = None,
    ) -> None: ...


class InvitationNotifier(Protocol):
    def notify(self, organization_id: UUID, invitation: Invitation) -> None: ...


class OrganizationService:
    def __init__(self, organizations: OrganizationRepository, audit: AuditLog) -> None:
        self._organizations = organizations
        self._audit = audit

    def create(self, user_id: UUID, name: str) -> OrganizationSummary:
        organization = self._organizations.create(name, user_id)
        self._audit.record(organization.id, user_id, "organization.created", organization.id)
        return organization

    def list_for_user(self, user_id: UUID) -> list[OrganizationSummary]:
        return self._organizations.list_for_user(user_id)


class MemberService:
    def __init__(self, members: MemberRepository, audit: AuditLog) -> None:
        self._members = members
        self._audit = audit

    def list(self, actor: Actor) -> list[Member]:
        return self._members.list(actor.organization_id)

    def change_role(self, actor: Actor, member_id: UUID, role: Role) -> Member:
        # Locking first keeps two owners from demoting each other at the same time.
        owners = self._members.lock_and_count_owners(actor.organization_id)
        member = self._get(actor, member_id)
        ensure_can_change_role(actor, member, role, owners)
        self._members.set_role(actor.organization_id, member_id, role)
        self._audit.record(
            actor.organization_id,
            actor.user_id,
            "member.role_changed",
            member.user_id,
            {"from": member.role, "to": role},
        )
        return self._get(actor, member_id)

    def remove(self, actor: Actor, member_id: UUID) -> None:
        owners = self._members.lock_and_count_owners(actor.organization_id)
        member = self._get(actor, member_id)
        ensure_can_remove(actor, member, owners)
        self._members.remove(actor.organization_id, member_id)
        self._audit.record(actor.organization_id, actor.user_id, "member.removed", member.user_id)

    def _get(self, actor: Actor, member_id: UUID) -> Member:
        member = self._members.get(actor.organization_id, member_id)
        if member is None:
            raise NotFoundError("member_not_found", "Pessoa não encontrada.")
        return member


class InvitationService:
    def __init__(
        self,
        invitations: InvitationRepository,
        members: MemberRepository,
        notifier: InvitationNotifier,
        audit: AuditLog,
    ) -> None:
        self._invitations = invitations
        self._members = members
        self._notifier = notifier
        self._audit = audit

    def list_pending(self, actor: Actor) -> list[Invitation]:
        ensure_can_manage(actor)
        return self._invitations.list_pending(actor.organization_id)

    def invite(self, actor: Actor, email: str, role: Role, now: datetime) -> Invitation:
        ensure_can_assign(actor, role)
        email = email.lower()
        if self._members.find_by_email(actor.organization_id, email):
            raise ConflictError("already_member", "Essa pessoa já faz parte da organização.")
        invitation = self._invitations.replace_pending(
            actor.organization_id, email, role, now + INVITATION_LIFETIME
        )
        self._notifier.notify(actor.organization_id, invitation)
        self._audit.record(
            actor.organization_id,
            actor.user_id,
            "invitation.created",
            invitation.id,
            {"role": role},
        )
        return invitation

    def revoke(self, actor: Actor, invitation_id: UUID) -> None:
        ensure_can_manage(actor)
        if not self._invitations.delete_pending(actor.organization_id, invitation_id):
            raise NotFoundError("invitation_not_found", "Convite não encontrado.")
        self._audit.record(
            actor.organization_id, actor.user_id, "invitation.revoked", invitation_id
        )

    def accept(
        self,
        organization_id: UUID,
        invitation_id: UUID,
        user_id: UUID,
        verified_emails: set[str],
        now: datetime,
    ) -> None:
        invitation = self._invitations.lock_pending(organization_id, invitation_id)
        if (
            invitation is None
            or invitation.expires_at <= now
            or invitation.email not in verified_emails
        ):
            raise invalid_invitation()
        if self._members.find_by_email(organization_id, invitation.email):
            raise ConflictError("already_member", "Você já faz parte da organização.")
        self._members.add(organization_id, user_id, invitation.role)
        self._invitations.mark_accepted(organization_id, invitation_id, now)
        self._audit.record(
            organization_id,
            user_id,
            "invitation.accepted",
            invitation_id,
            {"role": invitation.role},
        )


def invalid_invitation() -> NotFoundError:
    """One answer for every cause, so that it reveals nothing about the invitation."""
    return NotFoundError(
        "invalid_invitation", "Convite inválido, vencido ou enviado para outro e-mail."
    )
