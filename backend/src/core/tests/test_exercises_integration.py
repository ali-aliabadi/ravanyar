from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Booking, BookingStatus, Exercise, Purpose, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
TEXT = "تمرین ساختگی برای آزمون برنامه‌ریز"


def test_therapist_assigns_and_client_tracks_exercise(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 960, timedelta(hours=-2))
    sessions = get("/api/therapist/exercises/sessions", therapist)
    assert [s["booking_id"] for s in sessions.json()] == [booking_id]
    path = f"/api/therapist/exercises/{booking_id}"
    new = post(path, therapist, {"text": TEXT})
    assert new.status_code == 201
    exercise_id = new.json()["id"]
    assignments = get("/api/me/exercises", client)
    assert assignments["Cache-Control"] == "no-store"
    assert assignments.json()["items"][0]["text"] == TEXT
    assert assignments.json()["items"][0]["complete"] is False
    url = f"/api/me/exercises/{exercise_id}"
    for completed in (True, True, False):
        assert Client().put(url, {"complete": completed}, JSON, **bearer(client)).status_code == 204
        assert get(path, therapist).json()["items"][0]["complete"] is completed


def test_exercises_reject_future_cancelled_and_unrelated_appointments(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 963, timedelta(hours=2))
    path = f"/api/therapist/exercises/{booking_id}"
    assert get("/api/therapist/exercises/sessions", therapist).json() == []
    assert post(path, therapist, {"text": TEXT}).status_code == 409
    stranger = sign_in(make_phone(965), role="therapist")
    assert post(path, stranger, {"text": TEXT}).status_code == 404
    assert post(path, client, {"text": TEXT}).status_code == 403
    booking = Booking.objects.get(pk=booking_id)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now() - timedelta(days=1))
    Booking.objects.filter(pk=booking_id).update(status=BookingStatus.CANCELLED)
    assert post(path, therapist, {"text": TEXT}).status_code == 409


def test_exercise_privacy_and_deletion(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 967, timedelta(hours=-2))
    path = f"/api/therapist/exercises/{booking_id}"
    exercise_id = post(path, therapist, {"text": TEXT}).json()["id"]
    blob = bytes(Exercise.objects.get(pk=exercise_id).payload_ct)
    assert TEXT.encode() not in blob and b'"complete"' not in blob
    stranger = sign_in(make_phone(969))
    assert get("/api/me/exercises", stranger).json()["items"] == []
    url = f"/api/me/exercises/{exercise_id}"
    assert Client().put(url, {"complete": True}, JSON, **bearer(stranger)).status_code == 404
    assert get(path, therapist).json()["items"][0]["text"] == TEXT
    assert AccessLog.objects.filter(purpose=Purpose.EXERCISE, actor__role="therapist").exists()
    assert Client().delete("/api/me", **bearer(therapist)).status_code == 204
    assert not Exercise.objects.filter(pk=exercise_id).exists()
    assert get("/api/me/exercises", client).json()["items"] == []


def test_therapist_can_only_assign_catalog_resources_to_own_client(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 970, timedelta(hours=-2))
    stranger = sign_in(make_phone(972), role="therapist")
    path = f"/api/therapist/exercises/{booking_id}"
    catalog = get("/api/resources", client)
    assert catalog.status_code == 200
    resource = next(item for item in catalog.json() if item["id"] == "sleep-guide")
    assert post(path, stranger, {"resource_id": resource["id"]}).status_code == 404
    assert post(path, therapist, {"resource_id": "https://example.com/"}).status_code == 422
    assert post(path, therapist, {"text": "  "}).status_code == 422

    assigned = post(path, therapist, {"resource_id": resource["id"]})
    assert assigned.status_code == 201
    entry_id = assigned.json()["id"]
    assert b"sleep-guide" not in bytes(Exercise.objects.get(pk=entry_id).payload_ct)
    path_to_complete = f"/api/me/exercises/{entry_id}"
    assert (
        Client().put(path_to_complete, {"complete": True}, JSON, **bearer(client)).status_code
        == 204
    )
    assert get("/api/me/exercises", client).json()["items"][0]["resource"] == resource
    assert get(path, therapist).json()["items"][0]["resource"] == resource
    assert get(path, therapist).json()["items"][0]["complete"] is True
    assert get("/api/me/exercises", sign_in(make_phone(973))).json()["items"] == []
