from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import pytest
from django.test import Client

from core.models import AccessLog, Booking, Purpose, Review, SessionAttendance, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_attendance_is_recorded_by_the_therapist_and_read_by_the_participants(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 840, timedelta(hours=-2))
    identity = UUID(booking_id)
    other = sign_in(make_phone(842))
    other_therapist = sign_in(make_phone(843), role="therapist")
    path = f"/api/bookings/{booking_id}/attendance"
    app = Client()

    def save(token: str, result: str | None) -> int:
        return app.put(path, {"result": result}, "application/json", **bearer(token)).status_code

    assert get(path, client).json() == {"result": None}
    assert get(path, other).status_code == 404
    assert save(client, "held") == 403
    assert save(other_therapist, "held") == 404
    assert save(therapist, "held") == 204
    opened = get(path, client)
    assert opened["Cache-Control"] == "no-store" and opened.json() == {"result": "held"}
    assert b"held" not in bytes(SessionAttendance.objects.get(pk=identity).result_ct)
    assert get(path, therapist).json() == {"result": "held"}
    assert AccessLog.objects.filter(
        purpose=Purpose.SESSION_ATTENDANCE, actor__role="therapist"
    ).exists()
    assert save(therapist, "interrupted") == 204
    assert get(path, client).json() == {"result": "interrupted"}
    assert save(therapist, None) == 204
    assert get(path, client).json() == {"result": None}
    assert save(therapist, "did_not_take_place") == 204

    booked = Booking.objects.get(pk=booking_id)
    profile = TherapistProfile.objects.filter(account_id=booked.slot.therapist_id)
    profile.update(status=Review.SUBMITTED)
    assert save(therapist, "held") == 404
    assert get(path, therapist).status_code == 404
    assert get(path, client).json() == {"result": "did_not_take_place"}
    assert app.delete("/api/me", **bearer(therapist)).status_code == 204
    assert not SessionAttendance.objects.filter(pk=identity).exists()


def test_attendance_is_unavailable_until_the_call_window_closes(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 844, timedelta(minutes=-55))
    path = f"/api/bookings/{booking_id}/attendance"
    assert get(path, client).status_code == 409
    assert (
        Client().put(path, {"result": "held"}, "application/json", **bearer(therapist)).status_code
        == 409
    )
    assert not SessionAttendance.objects.exists()
