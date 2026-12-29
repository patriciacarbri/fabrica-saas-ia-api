from functools import partial
from uuid import UUID

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction

from organizations.application import invalid_invitation
from organizations.domain import Invitation
from organizations.models import Organization

SALT = "organizations.invitation"


def create_token(organization_id: UUID, invitation_id: UUID) -> str:
    return signing.dumps([str(organization_id), str(invitation_id)], salt=SALT)


def read_token(token: str) -> tuple[UUID, UUID]:
    """Expiry and revocation are checked in the database, not here."""
    try:
        organization_id, invitation_id = signing.loads(token, salt=SALT)
    except signing.BadSignature as error:
        raise invalid_invitation() from error
    return UUID(organization_id), UUID(invitation_id)


class EmailInvitationNotifier:
    def notify(self, organization_id: UUID, invitation: Invitation) -> None:
        name = Organization.objects.get(id=organization_id).name
        # Kept after "#", so that the token never reaches server or proxy logs.
        link = f"{settings.PUBLIC_URL}/convite#{create_token(organization_id, invitation.id)}"
        send = partial(
            send_mail,
            subject="Você recebeu um convite",
            message=(
                f"Você foi convidado para participar de {name}.\n\n"
                f"Para aceitar, acesse:\n{link}\n\n"
                "O convite vale por 3 dias. Se não esperava por ele, ignore esta mensagem."
            ),
            from_email=None,
            recipient_list=[invitation.email],
        )
        # A mail failure is logged and must not undo an invitation that can be sent again.
        transaction.on_commit(send, robust=True)
