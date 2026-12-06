"""SPEC-0005: joining a booked session's call. Services.

The room is the booking id. Only its client and therapist get a token, only while the booking
is booked and the call window is open, and the token expires when the window closes.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.utils import timezone

from core import notes, rooms
from core.booking import CLOSES, OPENS
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Booking, BookingStatus, Role


@dataclass(frozen=True)
class Call:
    token: str
    role: str  # "client" or "therapist"
    closes_at: datetime
    assistant: bool  # both agreed to the AI summary, so the note-taker may join


def _party(account: Account, booking_id: UUID) -> tuple[Booking, str]:
    found = Booking.objects.select_related("client", "slot__therapist").filter(pk=booking_id)
    if account.role == Role.CLIENT:
        booking, role = found.filter(client=account).first(), "client"
    elif account.role == Role.THERAPIST:
        booking, role = found.filter(slot__therapist=account).first(), "therapist"
    else:
        booking, role = None, ""
    if booking is None:
        raise NotFoundError
    return booking, role


def join(account: Account, booking_id: UUID) -> Call:
    booking, role = _party(account, booking_id)
    start, now = booking.slot.start_at, timezone.now()
    if booking.status != BookingStatus.BOOKED or not start - OPENS <= now < start + CLOSES:
        raise WrongStateError
    closes = start + CLOSES
    return Call(rooms.token(role, booking.pk, closes), role, closes, notes.assisted(booking))
