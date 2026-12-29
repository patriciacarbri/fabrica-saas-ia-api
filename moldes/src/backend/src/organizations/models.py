from uuid import uuid4

from django.conf import settings
from django.db import models

from organizations.domain import Role

ROLE_CHOICES = [
    (Role.OWNER.value, "Proprietário"),
    (Role.ADMIN.value, "Administrador"),
    (Role.MEMBER.value, "Membro"),
]


class Organization(models.Model):
    """The tenant. Every table with a foreign key to it needs row-level security."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField("nome", max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "organização"

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"], name="organizations_one_membership_per_user"
            )
        ]

    def __str__(self) -> str:
        return f"{self.user_id} ({self.role})"


class Invitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    email = models.EmailField()
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=models.Q(accepted_at__isnull=True),
                name="organizations_one_pending_invitation",
            )
        ]

    def __str__(self) -> str:
        return str(self.id)
