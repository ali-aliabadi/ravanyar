"""SPEC-0005: joining a booked session's call. Services.

The room is the booking id. Only its client and therapist get a token, only while the booking
is booked and the call window is open, and the token expires when the window closes.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core import notes, rooms
from core.booking import CLOSES, OPENS, participant
from core.errors import WrongStateError
from core.models import Account, Booking, BookingStatus


@dataclass(frozen=True)
class Call:
    token: str
    role: str  # "client" or "therapist"
    closes_at: datetime
    assistant: bool  # both agreed to the AI summary, so the note-taker may join


@dataclass(frozen=True)
class CallWindow:
    opens_at: datetime
    closes_at: datetime
    server_now: datetime


def _window(booking: Booking) -> CallWindow:
    if (
        booking.status != BookingStatus.BOOKED
        or not booking.client.is_active
        or not booking.slot.therapist.is_active
    ):
        raise WrongStateError
    start = booking.slot.start_at
    return CallWindow(start - OPENS, start + CLOSES, timezone.now())


def window(account: Account, booking_id: UUID) -> CallWindow:
    booking, _ = participant(account, booking_id)
    return _window(booking)


@transaction.atomic
def join(account: Account, booking_id: UUID) -> Call:
    booking, role = participant(account, booking_id, lock=True)
    timing = _window(booking)
    if not timing.opens_at <= timing.server_now < timing.closes_at:
        raise WrongStateError
    closes = timing.closes_at
    rooms.provision(booking.pk, closes)
    return Call(rooms.token(role, booking.pk, closes), role, closes, notes.assisted(booking))
