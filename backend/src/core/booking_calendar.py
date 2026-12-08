"""SPEC-0033: the minimum calendar information for an upcoming appointment."""

from datetime import UTC, datetime
from uuid import UUID

from django.utils import timezone

from core import booking
from core.access import authorize
from core.errors import WrongStateError
from core.models import Account, BookingStatus, Purpose, Role
from core.verification import require_role


def _timestamp(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def appointment(owner: Account, booking_id: UUID) -> str:
    require_role(owner, Role.CLIENT)
    appointment, _ = booking.participant(owner, booking_id)
    start = appointment.slot.start_at
    now = timezone.now()
    if appointment.status != BookingStatus.BOOKED or start <= now:
        raise WrongStateError
    authorize(owner, owner, Purpose.BOOKING)
    return "\r\n".join(
        (
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Appointment Calendar//EN",
            "BEGIN:VEVENT",
            f"UID:{appointment.pk}@appointment.invalid",
            f"DTSTAMP:{_timestamp(now)}",
            f"DTSTART:{_timestamp(start)}",
            f"DTEND:{_timestamp(start + booking.SESSION)}",
            "SUMMARY:Appointment",
            "CLASS:PRIVATE",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        )
    )
