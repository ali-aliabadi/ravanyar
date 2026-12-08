"""Private exercise text for actively assigned workshop groups."""

from dataclasses import dataclass
from datetime import datetime, timedelta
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


@dataclass(frozen=True)
class Round:
    ends_at: datetime | None
    can_start: bool = False


def _live(workshop: Workshop, now: datetime) -> bool:
    return (
        workshop.published_at is not None
        and workshop.group_size is not None
        and workshop.start_at <= now < workshop.end_at
    )


def _ends_at(workshop: Workshop, now: datetime) -> datetime | None:
    end = workshop.breakout_round_ends_at
    return end if _live(workshop, now) and end is not None and now < end else None


def attendee_round(client: Account, identity: UUID) -> Round:
    require_role(client, Role.CLIENT)
    seat = (
        breakout_workshop_seats(client)
        .filter(workshop_id=identity)
        .select_related("workshop")
        .first()
    )
    if seat is None:
        raise NotFoundError
    return Round(_ends_at(seat.workshop, timezone.now()))


def organizer_round(owner: Account, identity: UUID) -> Round:
    workshop = _own_approved(owner, identity)
    now = timezone.now()
    end = _ends_at(workshop, now)
    return Round(end, end is None and _live(workshop, now))


@transaction.atomic
def start_round(owner: Account, identity: UUID, minutes: int) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    now = timezone.now()
    if not _live(workshop, now):
        raise WrongStateError
    if _ends_at(workshop, now) is None:
        workshop.breakout_round_ends_at = min(workshop.end_at, now + timedelta(minutes=minutes))
        workshop.save(update_fields=["breakout_round_ends_at"])


@transaction.atomic
def stop_round(owner: Account, identity: UUID) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    if workshop.breakout_round_ends_at is not None:
        workshop.breakout_round_ends_at = None
        workshop.save(update_fields=["breakout_round_ends_at"])
