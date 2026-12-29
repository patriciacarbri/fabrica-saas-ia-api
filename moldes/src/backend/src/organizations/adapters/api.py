from datetime import datetime
from typing import Annotated
from uuid import UUID

from allauth.account.models import EmailAddress
from django.http import HttpRequest
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.throttling import UserRateThrottle
from pydantic import EmailStr, StringConstraints

from audit.log import DatabaseAuditLog
from organizations.adapters.authentication import (
    UserSession,
    activate_organization,
    active_organization_id,
    current_actor,
    current_user,
)
from organizations.adapters.invitation_email import EmailInvitationNotifier, read_token
from organizations.adapters.repositories import (
    DjangoInvitationRepository,
    DjangoMemberRepository,
    DjangoOrganizationRepository,
)
from organizations.application import InvitationService, MemberService, OrganizationService
from organizations.domain import Invitation, Member, OrganizationSummary, Role
from shared.database import set_access_context
from shared.errors import NotFoundError

router = Router(tags=["organizations"])

audit_log = DatabaseAuditLog()
organization_service = OrganizationService(DjangoOrganizationRepository(), audit_log)
member_service = MemberService(DjangoMemberRepository(), audit_log)
invitation_service = InvitationService(
    DjangoInvitationRepository(), DjangoMemberRepository(), EmailInvitationNotifier(), audit_log
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class OrganizationIn(Schema):
    name: Name


class OrganizationOut(Schema):
    id: UUID
    name: str
    role: Role


class ProfileOut(Schema):
    id: UUID
    email: str
    organizations: list[OrganizationOut]
    active_organization_id: UUID | None


class MemberOut(Schema):
    id: UUID
    user_id: UUID
    email: str
    role: Role


class RoleIn(Schema):
    role: Role


class InvitationIn(Schema):
    email: EmailStr
    role: Role


class InvitationOut(Schema):
    id: UUID
    email: str
    role: Role
    expires_at: datetime


class TokenIn(Schema):
    token: str


@router.get("/me", auth=UserSession(), response=ProfileOut)
def get_profile(request: HttpRequest) -> ProfileOut:
    user = current_user(request)
    organizations = [
        OrganizationOut(id=o.id, name=o.name, role=o.role)
        for o in organization_service.list_for_user(user.id)
    ]
    return ProfileOut(
        id=user.id,
        email=user.email,
        organizations=organizations,
        active_organization_id=active_organization_id(request, {o.id for o in organizations}),
    )


@router.post("/organizations", auth=UserSession(), response={201: OrganizationOut})
def create_organization(
    request: HttpRequest, payload: OrganizationIn
) -> Status[OrganizationSummary]:
    organization = organization_service.create(current_user(request).id, payload.name)
    activate_organization(request, organization.id)
    return Status(201, organization)


@router.post(
    "/organizations/{uuid:organization_id}/activate", auth=UserSession(), response={204: None}
)
def activate(request: HttpRequest, organization_id: UUID) -> Status[None]:
    organizations = organization_service.list_for_user(current_user(request).id)
    if organization_id not in {o.id for o in organizations}:
        raise NotFoundError("organization_not_found", "Organização não encontrada.")
    activate_organization(request, organization_id)
    return Status(204, None)


@router.get("/members", response=list[MemberOut])
def list_members(request: HttpRequest) -> list[Member]:
    return member_service.list(current_actor(request))


@router.patch("/members/{uuid:member_id}", response=MemberOut)
def change_member_role(request: HttpRequest, member_id: UUID, payload: RoleIn) -> Member:
    return member_service.change_role(current_actor(request), member_id, payload.role)


@router.delete("/members/{uuid:member_id}", response={204: None})
def remove_member(request: HttpRequest, member_id: UUID) -> Status[None]:
    member_service.remove(current_actor(request), member_id)
    return Status(204, None)


@router.get("/invitations", response=list[InvitationOut])
def list_invitations(request: HttpRequest) -> list[Invitation]:
    return invitation_service.list_pending(current_actor(request))


@router.post("/invitations", response={201: InvitationOut}, throttle=[UserRateThrottle("30/h")])
def create_invitation(request: HttpRequest, payload: InvitationIn) -> Status[Invitation]:
    return Status(
        201,
        invitation_service.invite(
            current_actor(request), payload.email, payload.role, timezone.now()
        ),
    )


@router.delete("/invitations/{uuid:invitation_id}", response={204: None})
def revoke_invitation(request: HttpRequest, invitation_id: UUID) -> Status[None]:
    invitation_service.revoke(current_actor(request), invitation_id)
    return Status(204, None)


@router.post("/invitations/accept", auth=UserSession(), response={204: None})
def accept_invitation(request: HttpRequest, payload: TokenIn) -> Status[None]:
    user = current_user(request)
    # The organization comes from a token signed by this server, not from free input.
    organization_id, invitation_id = read_token(payload.token)
    set_access_context(user.id, organization_id)
    verified = EmailAddress.objects.filter(user=user, verified=True)
    emails = {email.lower() for email in verified.values_list("email", flat=True)}
    invitation_service.accept(organization_id, invitation_id, user.id, emails, timezone.now())
    activate_organization(request, organization_id)
    return Status(204, None)
