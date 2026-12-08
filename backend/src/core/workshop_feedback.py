"""An attendee's private rating of a completed workshop."""

from uuid import UUID

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role, WorkshopRegistration
from core.verification import require_role
from core.workshop_attendance import completed_seat


def _location(seat: WorkshopRegistration) -> bytes:
    return aad("core_workshopregistration", "feedback", seat.workshop_id)


def read(client: Account, identity: UUID) -> int | None:
    seat = completed_seat(client, identity)
    if seat.feedback_ct is None:
        return None
    grant = authorize(client, client, Purpose.WORKSHOP_FEEDBACK)
    return int(unseal(grant, client, _location(seat), bytes(seat.feedback_ct)))


@transaction.atomic
def set_score(client: Account, identity: UUID, score: int | None) -> None:
    require_role(client, Role.CLIENT)
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    seat = completed_seat(owner, identity)
    seat.feedback_ct = (
        seal(owner, _location(seat), str(score).encode()) if score is not None else None
    )
    seat.save(update_fields=["feedback_ct"])
