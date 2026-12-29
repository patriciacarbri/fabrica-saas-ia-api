"""Turns the session cookie into an identity and opens the database access context."""

from typing import cast
from uuid import UUID

from django.http import HttpRequest
from ninja.security import SessionAuth

from accounts.models import User
from organizations.domain import Actor, Role
from organizations.models import Membership
from shared.database import set_access_context
from shared.errors import ForbiddenError

SESSION_KEY = "organization_id"


class UserSession(SessionAuth):
    """For the few routes that make sense before choosing an organization."""

    def authenticate(self, request: HttpRequest, key: str | None) -> User | None:
        if not request.user.is_authenticated:
            return None
        set_access_context(request.user.pk, None)
        return cast(User, request.user)


class OrganizationSession(SessionAuth):
    """Default for every route. The organization comes from the session, never from input."""

    def authenticate(self, request: HttpRequest, key: str | None) -> Actor | None:
        if not request.user.is_authenticated:
            return None
        user_id = request.user.pk
        set_access_context(user_id, None)
        # Checked on every request, so that a removed person loses access immediately.
        memberships = {m.organization_id: m for m in Membership.objects.filter(user_id=user_id)}
        organization_id = active_organization_id(request, set(memberships))
        membership = memberships[organization_id] if organization_id else None
        if membership is None:
            raise ForbiddenError("organization_required", "Escolha uma organização.")
        set_access_context(user_id, membership.organization_id)
        return Actor(user_id, membership.organization_id, Role(membership.role))


def active_organization_id(request: HttpRequest, joined: set[UUID]) -> UUID | None:
    """The one chosen in this session or, when none was chosen, the only one there is."""
    chosen = request.session.get(SESSION_KEY)
    if chosen is None:
        return next(iter(joined)) if len(joined) == 1 else None
    return next((id_ for id_ in joined if str(id_) == chosen), None)


def activate_organization(request: HttpRequest, organization_id: UUID) -> None:
    request.session[SESSION_KEY] = str(organization_id)


def current_user(request: HttpRequest) -> User:
    return cast(User, request.auth)  # type: ignore[attr-defined]


def current_actor(request: HttpRequest) -> Actor:
    return cast(Actor, request.auth)  # type: ignore[attr-defined]
