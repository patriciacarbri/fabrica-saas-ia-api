from datetime import datetime
from uuid import UUID

from django.db.models import OuterRef, QuerySet, Subquery
from django.http import HttpRequest
from ninja import Router, Schema
from ninja.pagination import LimitOffsetPagination, paginate

from accounts.models import User
from audit.models import AuditEvent
from organizations.adapters.authentication import current_actor
from organizations.domain import ensure_can_manage

router = Router(tags=["audit"])


class AuditEventOut(Schema):
    id: UUID
    action: str
    actor_email: str | None
    target_id: UUID
    details: dict[str, str]
    created_at: datetime


@router.get("/audit-events", response=list[AuditEventOut])
@paginate(LimitOffsetPagination)
def list_audit_events(request: HttpRequest) -> QuerySet[AuditEvent]:
    actor = current_actor(request)
    ensure_can_manage(actor)
    actor_email = User.objects.filter(id=OuterRef("actor_id")).values("email")
    return AuditEvent.objects.filter(organization_id=actor.organization_id).annotate(
        actor_email=Subquery(actor_email)
    )
