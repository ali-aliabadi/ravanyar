from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Booking, CareGoal, Slot
from core.tests.conftest import bearer
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ME = "/api/me/record/goals"
THERAPIST = "/api/therapist/care-goals"
TEXT = "هدف ساختگی برای پیگیری"
JSON = "application/json"


def test_goals_stay_with_the_client_across_the_authors_sessions(
    sign_in: Callable[..., str],
) -> None:
    clinician, client, booking_id = session(sign_in, 575, timedelta(days=-2))
    created = post(f"{THERAPIST}/{booking_id}", clinician, {"text": TEXT})
    assert created.status_code == 201
    entry = created.json()["id"]
    (first,) = get(ME, client).json()["items"]
    assert (first["id"], first["text"], first["state"]) == (entry, TEXT, "active")
    prior = Booking.objects.get(pk=booking_id)
    next_time = timezone.now() - timedelta(hours=2)
    slot = Slot.objects.create(therapist_id=prior.slot.therapist_id, start_at=next_time)
    later = Booking.objects.create(client_id=prior.client_id, slot=slot)
    assert get(f"{THERAPIST}/{later.pk}", clinician).json()["items"] == [first]
    assert (
        Client()
        .put(f"{THERAPIST}/{entry}/status", {"state": "reached"}, JSON, **bearer(clinician))
        .status_code
        == 204
    )
    assert get(ME, client).json()["items"][0]["state"] == "reached"
    history = get("/api/me/record/access-history", client).json()["items"]
    assert any(log["purpose"] == "care_goal" for log in history)


def test_goal_privacy_survives_account_boundaries_and_deletion(sign_in: Callable[..., str]) -> None:
    clinician, client, booking_id = session(sign_in, 577, timedelta(hours=-2))
    other, outsider, other_id = session(sign_in, 579, timedelta(hours=-2))
    created = post(f"{THERAPIST}/{booking_id}", clinician, {"text": TEXT})
    assert created.status_code == 201
    entry = created.json()["id"]
    ciphertext = bytes(CareGoal.objects.get(pk=entry).payload_ct)
    assert TEXT.encode() not in ciphertext and b'"active"' not in ciphertext
    assert get(ME, client)["Cache-Control"] == "no-store"
    assert get(ME, outsider).json()["items"] == []
    assert get(f"{THERAPIST}/{other_id}", clinician).status_code == 404
    assert get(f"{THERAPIST}/{booking_id}", other).status_code == 404
    another_practice = Booking.objects.get(pk=other_id).slot.therapist_id
    another_slot = Slot.objects.create(
        therapist_id=another_practice, start_at=timezone.now() - timedelta(days=1)
    )
    same_client = Booking.objects.create(
        client_id=Booking.objects.get(pk=booking_id).client_id, slot=another_slot
    )
    assert get(f"{THERAPIST}/{same_client.pk}", other).json()["items"] == []
    assert (
        Client()
        .put(f"{THERAPIST}/{entry}/status", {"state": "closed"}, JSON, **bearer(other))
        .status_code
        == 404
    )
    assert Client().delete("/api/me", **bearer(clinician)).status_code == 204
    assert not CareGoal.objects.filter(pk=entry).exists()
    assert get(ME, client).json()["items"] == []


def test_preparation_only_opens_the_authors_existing_goals(sign_in: Callable[..., str]) -> None:
    author, client, appointment = session(sign_in, 595, timedelta(hours=-2))
    other, _, _ = session(sign_in, 597, timedelta(hours=-2))
    created = post(f"{THERAPIST}/{appointment}", author, {"text": TEXT})
    assert created.status_code == 201
    old = Booking.objects.get(pk=appointment)
    slot = Slot.objects.create(
        therapist_id=old.slot.therapist_id, start_at=timezone.now() + timedelta(days=2)
    )
    upcoming = Booking.objects.create(client_id=old.client_id, slot=slot)
    route = f"{THERAPIST}/{upcoming.pk}"
    result = get(route, author)
    assert result["Cache-Control"] == "no-store"
    assert [item["id"] for item in result.json()["items"]] == [created.json()["id"]]
    assert get(route, other).status_code == 404
    assert get(route, client).status_code == 403
    assert post(route, author, {"text": TEXT}).status_code == 409
    Booking.objects.filter(pk=upcoming.pk).update(status="cancelled")
    assert get(route, author).status_code == 409
