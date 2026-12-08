"""Private experience ratings for a client's finished bookings."""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core import booking
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Booking, BookingStatus, Purpose, Role, SessionFeedback
from core.verification import require_role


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


def read(client: Account, identity: UUID) -> int | None:
    session = _finished(client, identity)
    feedback = SessionFeedback.objects.filter(booking=session).first()
    if feedback is None:
        return None
    owner = session.client
    grant = authorize(client, owner, Purpose.SESSION_FEEDBACK)
    return int(unseal(grant, owner, _location(identity), bytes(feedback.score_ct)))


@transaction.atomic
def write(client: Account, identity: UUID, score: int) -> None:
    session = _finished(client, identity)
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    SessionFeedback.objects.update_or_create(
        booking=session,
        defaults={"score_ct": seal(owner, _location(identity), str(score).encode())},
    )


def remove(client: Account, identity: UUID) -> None:
    session = _finished(client, identity)
    SessionFeedback.objects.filter(booking=session).delete()


def forget(client: Account) -> None:
    SessionFeedback.objects.filter(booking__client=client).delete()
