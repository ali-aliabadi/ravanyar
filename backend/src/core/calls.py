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
from core.models import Account, BookingStatus


@dataclass(frozen=True)
class Call:
    token: str
    role: str  # "client" or "therapist"
    closes_at: datetime
    assistant: bool  # both agreed to the AI summary, so the note-taker may join


@transaction.atomic
def join(account: Account, booking_id: UUID) -> Call:
    booking, role = participant(account, booking_id, lock=True)
    start, now = booking.slot.start_at, timezone.now()
    if (
        booking.status != BookingStatus.BOOKED
        or not booking.client.is_active
        or not booking.slot.therapist.is_active
        or not start - OPENS <= now < start + CLOSES
    ):
        raise WrongStateError
    closes = start + CLOSES
    rooms.provision(booking.pk, closes)
    return Call(rooms.token(role, booking.pk, closes), role, closes, notes.assisted(booking))
