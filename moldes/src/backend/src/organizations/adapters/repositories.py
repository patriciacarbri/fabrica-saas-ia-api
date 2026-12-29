"""First isolation layer: every query filters by the organization it was given."""

from datetime import datetime
from uuid import UUID, uuid4

from organizations import models
from organizations.domain import Invitation, Member, OrganizationSummary, Role
from shared.database import set_access_context


class DjangoOrganizationRepository:
    def create(self, name: str, owner_id: UUID) -> OrganizationSummary:
        organization_id = uuid4()
        # The policy only accepts rows of the current organization, so enter it first.
        set_access_context(owner_id, organization_id)
        models.Organization.objects.create(id=organization_id, name=name)
        models.Membership.objects.create(
            organization_id=organization_id, user_id=owner_id, role=Role.OWNER
        )
        return OrganizationSummary(organization_id, name, Role.OWNER)

    def list_for_user(self, user_id: UUID) -> list[OrganizationSummary]:
        memberships = (
            models.Membership.objects.filter(user_id=user_id)
            .select_related("organization")
            .order_by("organization__name", "id")
        )
        return [
            OrganizationSummary(m.organization_id, m.organization.name, Role(m.role))
            for m in memberships
        ]


class DjangoMemberRepository:
    def list(self, organization_id: UUID) -> list[Member]:
        rows = models.Membership.objects.filter(organization_id=organization_id)
        return [_to_member(row) for row in rows.select_related("user").order_by("user__email")]

    def get(self, organization_id: UUID, member_id: UUID) -> Member | None:
        rows = models.Membership.objects.filter(organization_id=organization_id, id=member_id)
        row = rows.select_related("user").first()
        return _to_member(row) if row else None

    def find_by_email(self, organization_id: UUID, email: str) -> Member | None:
        rows = models.Membership.objects.filter(
            organization_id=organization_id, user__email__iexact=email
        )
        row = rows.select_related("user").first()
        return _to_member(row) if row else None

    def lock_and_count_owners(self, organization_id: UUID) -> int:
        models.Organization.objects.select_for_update().get(id=organization_id)
        return models.Membership.objects.filter(
            organization_id=organization_id, role=Role.OWNER
        ).count()

    def add(self, organization_id: UUID, user_id: UUID, role: Role) -> None:
        models.Membership.objects.create(
            organization_id=organization_id, user_id=user_id, role=role
        )

    def set_role(self, organization_id: UUID, member_id: UUID, role: Role) -> None:
        models.Membership.objects.filter(organization_id=organization_id, id=member_id).update(
            role=role
        )

    def remove(self, organization_id: UUID, member_id: UUID) -> None:
        models.Membership.objects.filter(organization_id=organization_id, id=member_id).delete()


class DjangoInvitationRepository:
    def list_pending(self, organization_id: UUID) -> list[Invitation]:
        rows = models.Invitation.objects.filter(
            organization_id=organization_id, accepted_at__isnull=True
        )
        return [_to_invitation(row) for row in rows.order_by("email")]

    def replace_pending(
        self, organization_id: UUID, email: str, role: Role, expires_at: datetime
    ) -> Invitation:
        models.Invitation.objects.filter(
            organization_id=organization_id, email=email, accepted_at__isnull=True
        ).delete()
        row = models.Invitation.objects.create(
            organization_id=organization_id, email=email, role=role, expires_at=expires_at
        )
        return _to_invitation(row)

    def lock_pending(self, organization_id: UUID, invitation_id: UUID) -> Invitation | None:
        row = (
            models.Invitation.objects.select_for_update()
            .filter(organization_id=organization_id, id=invitation_id, accepted_at__isnull=True)
            .first()
        )
        return _to_invitation(row) if row else None

    def mark_accepted(self, organization_id: UUID, invitation_id: UUID, at: datetime) -> None:
        models.Invitation.objects.filter(organization_id=organization_id, id=invitation_id).update(
            accepted_at=at
        )

    def delete_pending(self, organization_id: UUID, invitation_id: UUID) -> bool:
        deleted, _ = models.Invitation.objects.filter(
            organization_id=organization_id, id=invitation_id, accepted_at__isnull=True
        ).delete()
        return deleted > 0


def _to_member(row: models.Membership) -> Member:
    return Member(row.id, row.user_id, row.user.email, Role(row.role))


def _to_invitation(row: models.Invitation) -> Invitation:
    return Invitation(row.id, row.email, Role(row.role), row.expires_at)
