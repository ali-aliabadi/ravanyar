"""Private exercise text for actively assigned workshop groups."""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core.access import authorize, breakout_workshop_seats, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Purpose, Role, Workshop
from core.verification import require_role
from core.workshops import _approved, _one, _own_approved


def _location(workshop: Workshop) -> bytes:
    return aad("core_workshop", "breakout", workshop.pk)


def _read(actor: Account, workshop: Workshop) -> str:
    owner = workshop.organizer
    grant = authorize(actor, owner, Purpose.WORKSHOP_BREAKOUT, resource=workshop.pk)
    if workshop.breakout_ct is None:
        return ""
    return unseal(grant, owner, _location(workshop), bytes(workshop.breakout_ct)).decode()


def attendee(client: Account, identity: UUID) -> str:
    require_role(client, Role.CLIENT)
    seat = (
        breakout_workshop_seats(client)
        .filter(workshop_id=identity)
        .select_related("workshop__organizer")
        .first()
    )
    if seat is None:
        raise NotFoundError
    return _read(client, seat.workshop)


def organizer(owner: Account, identity: UUID) -> str:
    workshop = _own_approved(owner, identity)
    if workshop.group_size is None:
        raise WrongStateError
    return _read(owner, workshop)


@transaction.atomic
def update(owner: Account, identity: UUID, text: str) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    if workshop.group_size is None or workshop.end_at <= timezone.now():
        raise WrongStateError
    workshop.breakout_ct = (
        seal(workshop.organizer, _location(workshop), text.encode()) if text else None
    )
    workshop.save(update_fields=["breakout_ct"])
