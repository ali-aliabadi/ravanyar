"""Private experience ratings for a client's finished bookings."""

import json
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core import booking
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Booking, BookingStatus, Purpose, Role, SessionFeedback
from core.verification import require_role

Ratings = dict[str, int | None]


def available(session: Booking) -> bool:
    return (
        session.status == BookingStatus.BOOKED
        and session.slot.start_at + booking.SESSION <= timezone.now()
    )


def _finished(client: Account, identity: UUID) -> Booking:
    require_role(client, Role.CLIENT)
    session, _ = booking.participant(client, identity)
    if not available(session):
        raise WrongStateError
    return session


def _location(identity: UUID) -> bytes:
    return aad("core_sessionfeedback", "score", identity)


def _ratings(client: Account, row: SessionFeedback) -> Ratings:
    grant = authorize(client, client, Purpose.SESSION_FEEDBACK)
    stored: Ratings | int = json.loads(
        unseal(grant, client, _location(row.booking_id), bytes(row.score_ct))
    )
    return {"score": stored} if isinstance(stored, int) else stored


def read(client: Account, identity: UUID) -> Ratings:
    session = _finished(client, identity)
    feedback = SessionFeedback.objects.filter(booking=session).first()
    return {"score": None} if feedback is None else _ratings(session.client, feedback)


def _active_owner(client: Account) -> Account:
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    return owner


@transaction.atomic
def write(client: Account, identity: UUID, scores: Ratings) -> None:
    session = _finished(client, identity)
    owner = _active_owner(client)
    existing = SessionFeedback.objects.filter(booking=session).first()
    values = _ratings(owner, existing) if existing is not None else {}
    for name, score in scores.items():
        if score is None:
            values.pop(name, None)
        else:
            values[name] = score
    SessionFeedback.objects.update_or_create(
        booking=session,
        defaults={"score_ct": seal(owner, _location(identity), json.dumps(values).encode())},
    )


@transaction.atomic
def remove(client: Account, identity: UUID) -> None:
    session = _finished(client, identity)
    _active_owner(client)
    SessionFeedback.objects.filter(booking=session).delete()


def forget(client: Account) -> None:
    SessionFeedback.objects.filter(booking__client=client).delete()
