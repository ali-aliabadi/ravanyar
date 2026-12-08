from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Booking, CareGoal, CareGoalStateEvent, Purpose, Slot
from core.planner_dates import tehran_today
from core.tests.conftest import bearer, make_phone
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


def test_care_goal_review_date_is_encrypted_and_legacy_state_updates_preserve_it(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 901, timedelta(hours=-2))
    path = f"{THERAPIST}/{booking_id}"
    today = tehran_today()
    due = (today + timedelta(days=3)).isoformat()
    invalid = (today - timedelta(days=1)).isoformat()
    assert post(path, therapist, {"text": TEXT, "review_on": invalid}).status_code == 422
    entry = post(path, therapist, {"text": TEXT, "review_on": due})
    assert entry.status_code == 201
    identity = entry.json()["id"]
    assert get(ME, client).json()["items"][0]["review_on"] == due
    assert get(path, therapist).json()["items"][0]["review_on"] == due
    assert due.encode() not in bytes(CareGoal.objects.get(pk=identity).payload_ct)
    app = Client()
    item = f"{THERAPIST}/{identity}/status"
    assert app.put(item, {"state": "reached"}, JSON, **bearer(therapist)).status_code == 204
    assert get(ME, client).json()["items"][0]["review_on"] == due
    newer = (today + timedelta(days=4)).isoformat()
    payload = {"state": "active", "review_on": newer}
    assert app.put(item, payload, JSON, **bearer(client)).status_code == 403
    assert app.put(item, payload, JSON, **bearer(therapist)).status_code == 204
    assert get(ME, client).json()["items"][0]["review_on"] == newer
    assert (
        app.put(item, {"state": "active", "review_on": None}, JSON, **bearer(therapist)).status_code
        == 204
    )
    assert "review_on" not in get(ME, client).json()["items"][0]


def test_care_goal_status_history_is_private_and_tracks_actual_changes(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 909, timedelta(hours=-2))
    other = sign_in(make_phone(911))
    identity = post(f"{THERAPIST}/{booking_id}", therapist, {"text": TEXT}).json()["id"]
    change = f"{THERAPIST}/{identity}/status"
    path = f"/api/care-goals/{identity}/history"
    app = Client()
    review = (tehran_today() + timedelta(days=2)).isoformat()
    assert (
        app.put(
            change, {"state": "active", "review_on": review}, JSON, **bearer(therapist)
        ).status_code
        == 204
    )
    assert app.put(change, {"state": "reached"}, JSON, **bearer(therapist)).status_code == 204
    assert app.put(change, {"state": "reached"}, JSON, **bearer(therapist)).status_code == 204
    assert app.put(change, {"state": "closed"}, JSON, **bearer(therapist)).status_code == 204
    response = get(path, client)
    assert response["Cache-Control"] == "no-store" and response.json()["count"] == 3
    events = response.json()["items"]
    assert [item["state"] for item in events] == ["closed", "reached", "active"]
    assert all(set(item) == {"state", "occurred_at"} for item in events)
    assert get(path, therapist).json()["items"] == events
    assert get(path, other).status_code == 404
    assert AccessLog.objects.filter(purpose=Purpose.CARE_GOAL, actor__role="therapist").exists()
    ciphertexts = CareGoalStateEvent.objects.values_list("state_ct", flat=True)
    assert all(b"reached" not in bytes(ct) for ct in ciphertexts)
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not CareGoalStateEvent.objects.exists()
