from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import seal
from core.crypto import aad
from core.models import AccessLog, Booking, Purpose, SessionFeedback, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"


def test_session_feedback_is_private_and_requires_an_ended_booking(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 618, timedelta(hours=2))
    other = sign_in(make_phone(620))
    path = f"/api/me/bookings/{identity}/feedback"
    app = Client()
    assert get(path, client).status_code == 409
    assert app.put(path, {"score": 3}, JSON, **bearer(client)).status_code == 409
    booking = Booking.objects.get(pk=identity)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now() - timedelta(hours=2))
    assert get(path, client).json() == {"score": None}
    assert get(path, other).status_code == 404
    assert get(path, therapist).status_code == 403
    assert app.put(path, {"score": True}, JSON, **bearer(client)).status_code == 422
    assert app.put(path, {"score": 6}, JSON, **bearer(client)).status_code == 422
    for score in (2, 2, 5):
        saved = app.put(path, {"score": score}, JSON, **bearer(client))
        assert saved.status_code == 204 and saved["Cache-Control"] == "no-store"
        result = get(path, client)
        assert result.json() == {"score": score} and result["Cache-Control"] == "no-store"
    stored = SessionFeedback.objects.get(booking_id=identity)
    assert bytes(stored.score_ct) != b"5"
    assert AccessLog.objects.filter(
        purpose=Purpose.SESSION_FEEDBACK, actor_id=booking.client_id
    ).exists()
    assert app.delete(path, **bearer(other)).status_code == 404
    assert app.delete(path, **bearer(client)).status_code == 204
    assert get(path, client).json() == {"score": None}
    assert app.put(path, {"score": 3}, JSON, **bearer(client)).status_code == 204
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not SessionFeedback.objects.exists()


def test_session_feedback_accepts_optional_dimensions_and_legacy_data(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 740, timedelta(hours=-2))
    path = f"/api/me/bookings/{identity}/feedback"
    app = Client()
    booking = Booking.objects.get(pk=identity)
    SessionFeedback.objects.create(
        booking=booking,
        score_ct=seal(booking.client, aad("core_sessionfeedback", "score", booking.pk), b"3"),
    )
    assert get(path, client).json() == {"score": 3}
    saved = {"score": 5, "punctuality": 4, "booking_ease": 3, "communication": 5}
    assert app.put(path, saved | {"punctuality": True}, JSON, **bearer(client)).status_code == 422
    assert app.put(path, saved, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json() == saved
    assert get(path, therapist).status_code == 403
    assert app.put(path, {"score": 4}, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json() == saved | {"score": 4}
    assert (
        app.put(path, {"score": 4, "booking_ease": None}, JSON, **bearer(client)).status_code == 204
    )
    assert get(path, client).json() == {"score": 4, "punctuality": 4, "communication": 5}
    assert b"punctuality" not in bytes(SessionFeedback.objects.get(booking=booking).score_ct)
