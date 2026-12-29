from uuid import uuid4

from django.db import models


class AuditEvent(models.Model):
    """Append-only: the application role has no UPDATE or DELETE on this table."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT)
    # Plain identifiers, so that history survives the removal of what it refers to.
    actor_id = models.UUIDField()
    action = models.CharField(max_length=60)
    target_id = models.UUIDField()
    # Never store personal data here: events cannot be erased.
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["organization", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.action} ({self.created_at:%Y-%m-%d %H:%M})"
