from collections.abc import Callable
from datetime import UTC, timedelta

import pytest
from django.utils import timezone

from core.booking import SESSION
from core.models import AccessLog, Booking, BookingStatus, Purpose, Slot
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_calendar_exports_only_upcoming_owned_booking_times(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 566, timedelta(hours=2))
    other = sign_in(make_phone(568))
    path = f"/api/me/bookings/{booking_id}/calendar"
    response = get(path, client)
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="appointment.ics"'
    booking = Booking.objects.get(pk=booking_id)
    start = booking.slot.start_at.astimezone(UTC)
    end = start + SESSION
    lines = response.content.decode().split("\r\n")
    assert [line.split(":", 1)[0] for line in lines] == [
        "BEGIN",
        "VERSION",
        "PRODID",
        "BEGIN",
        "UID",
        "DTSTAMP",
        "DTSTART",
        "DTEND",
        "SUMMARY",
        "CLASS",
        "END",
        "END",
        "",
    ]
    assert f"DTSTART:{start:%Y%m%dT%H%M%SZ}" in lines
    assert f"DTEND:{end:%Y%m%dT%H%M%SZ}" in lines
    assert "SUMMARY:Appointment" in lines
    assert "CLASS:PRIVATE" in lines
    assert AccessLog.objects.filter(actor_id=booking.client_id, purpose=Purpose.BOOKING).exists()
    assert get(path, other).status_code == 404
    assert get(path, therapist).status_code == 403
    for status in (BookingStatus.CANCELLED, BookingStatus.MOVED):
        Booking.objects.filter(pk=booking_id).update(status=status)
        assert get(path, client).status_code == 409
    Booking.objects.filter(pk=booking_id).update(status=BookingStatus.BOOKED)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now() - SESSION)
    assert get(path, client).status_code == 409


def test_therapist_calendar_preparation_reminder_is_private(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 580, timedelta(hours=2))
    other = sign_in(make_phone(582), role="therapist")
    path = f"/api/therapist/bookings/{booking_id}/calendar"
    response = get(path, therapist)
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="reminder.ics"'
    booking = Booking.objects.get(pk=booking_id)
    start = booking.slot.start_at.astimezone(UTC)
    end = start + SESSION
    content = response.content.decode()
    lines = content.split("\r\n")
    assert f"DTSTART:{start:%Y%m%dT%H%M%SZ}" in lines
    assert f"DTEND:{end:%Y%m%dT%H%M%SZ}" in lines
    assert "CLASS:PRIVATE" in lines and "SUMMARY:Appointment" in lines
    assert "TRIGGER:-PT15M" in lines and "DESCRIPTION:Appointment" in lines
    uid = next(line for line in lines if line.startswith("UID:"))
    assert uid in get(path, therapist).content.decode()
    assert all(str(identity) not in content for identity in (booking.pk, booking.client_id))
    assert get(path, other).status_code == 404
    assert get(path, client).status_code == 403
    for status in (BookingStatus.CANCELLED, BookingStatus.MOVED):
        Booking.objects.filter(pk=booking_id).update(status=status)
        assert get(path, therapist).status_code == 409
    Booking.objects.filter(pk=booking_id).update(status=BookingStatus.BOOKED)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now())
    assert get(path, therapist).status_code == 409
