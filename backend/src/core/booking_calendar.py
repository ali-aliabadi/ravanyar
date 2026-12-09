"""Private calendar events for an upcoming appointment."""

from uuid import UUID

from django.utils import timezone

from core import booking, exercises
from core.access import authorize
from core.calendar_files import private_event
from core.crypto import blind_index
from core.errors import WrongStateError
from core.models import Account, BookingStatus, Purpose, Role
from core.verification import require_role


def appointment(owner: Account, booking_id: UUID) -> str:
    require_role(owner, Role.CLIENT)
    appointment, _ = booking.participant(owner, booking_id)
    start = appointment.slot.start_at
    now = timezone.now()
    if appointment.status != BookingStatus.BOOKED or start <= now:
        raise WrongStateError
    authorize(owner, owner, Purpose.BOOKING)
    return private_event(
        uid=f"{appointment.pk}@appointment.invalid",
        summary="Appointment",
        product="Appointment Calendar",
        created=now,
        start=start,
        end=start + booking.SESSION,
    )


def therapist_reminder(therapist: Account, booking_id: UUID) -> str:
    appointment = exercises.booked_session(therapist, booking_id)
    start = appointment.slot.start_at
    now = timezone.now()
    if start <= now:
        raise WrongStateError
    authorize(therapist, therapist, Purpose.BOOKING)
    uid = blind_index(f"therapist-appointment-calendar:{booking_id}")[:32]
    return private_event(
        uid=f"{uid}@reminder.invalid",
        summary="Appointment",
        product="Appointment Calendar",
        created=now,
        start=start,
        end=start + booking.SESSION,
        reminder_minutes=15,
    )
