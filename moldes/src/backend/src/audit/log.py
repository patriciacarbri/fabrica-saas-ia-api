from uuid import UUID

from audit.models import AuditEvent


class DatabaseAuditLog:
    """Writes in the caller's transaction: an action and its record succeed or fail together."""

    def record(
        self,
        organization_id: UUID,
        actor_id: UUID,
        action: str,
        target_id: UUID,
        details: dict[str, str] | None = None,
    ) -> None:
        AuditEvent.objects.create(
            organization_id=organization_id,
            actor_id=actor_id,
            action=action,
            target_id=target_id,
            details=details or {},
        )
