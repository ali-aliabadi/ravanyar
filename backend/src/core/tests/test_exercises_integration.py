from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Booking, BookingStatus, Exercise, Purpose, Slot
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
TEXT = "تمرین ساختگی برای آزمون برنامه‌ریز"


def test_therapist_assigns_and_client_tracks_exercise(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 960, timedelta(hours=-2))
    sessions = get("/api/therapist/exercises/sessions", therapist)
    assert [s["booking_id"] for s in sessions.json()] == [booking_id]
    selected = get(f"/api/therapist/exercises/sessions?booking_id={booking_id}", therapist)
    assert selected["Cache-Control"] == "no-store"
    assert selected.json() == sessions.json()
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
    selection = f"/api/therapist/exercises/sessions?booking_id={booking_id}"
    assert get("/api/therapist/exercises/sessions", therapist).json() == []
    assert get(selection, therapist).status_code == 409
    assert post(path, therapist, {"text": TEXT}).status_code == 409
    stranger = sign_in(make_phone(965), role="therapist")
    assert get(selection, stranger).status_code == 404
    assert get(selection, client).status_code == 403
    assert post(path, stranger, {"text": TEXT}).status_code == 404
    assert post(path, client, {"text": TEXT}).status_code == 403
    booking = Booking.objects.get(pk=booking_id)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now() - timedelta(days=1))
    Booking.objects.filter(pk=booking_id).update(status=BookingStatus.CANCELLED)
    assert get(selection, therapist).status_code == 409
    assert post(path, therapist, {"text": TEXT}).status_code == 409


def test_client_can_read_only_the_selected_exercise(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 966, timedelta(hours=-2))
    other = sign_in(make_phone(968))
    assignments = f"/api/therapist/exercises/{booking_id}"
    selected = post(assignments, therapist, {"text": TEXT}).json()["id"]
    post(assignments, therapist, {"text": "Another invented exercise"})
    detail = f"/api/me/exercises/{selected}"
    before = AccessLog.objects.filter(purpose=Purpose.EXERCISE).count()
    assert get(detail, other).status_code == 404
    assert get(detail, therapist).status_code == 403
    assert AccessLog.objects.filter(purpose=Purpose.EXERCISE).count() == before

    read = get(detail, client)
    assert read.status_code == 200 and read["Cache-Control"] == "no-store"
    assert read.json()["id"] == selected and read.json()["text"] == TEXT
    assert AccessLog.objects.filter(purpose=Purpose.EXERCISE).count() == before + 1
    actor = Client()
    for completed in (True, False):
        assert actor.put(detail, {"complete": completed}, JSON, **bearer(client)).status_code == 204
        assert get(detail, client).json()["complete"] is completed
    assert actor.delete(f"{assignments}/{selected}", **bearer(therapist)).status_code == 204
    assert get(detail, client).status_code == 404
    assert get("/api/me/exercises", client).json()["count"] == 1


@pytest.mark.parametrize(("field", "interval"), [("repeat_days", 1), ("repeat_weeks", 7)])
def test_recurring_exercises_assign_all_dates_and_complete_independently(
    sign_in: Callable[..., str], field: str, interval: int
) -> None:
    therapist, client, booking_id = session(sign_in, 1756, timedelta(hours=-2))
    stranger = sign_in(make_phone(1758))
    path = f"/api/therapist/exercises/{booking_id}"
    today = tehran_today()
    recurrence = {"text": TEXT, field: 3}
    assert post(path, therapist, recurrence).status_code == 422
    assert (
        post(path, therapist, recurrence | {"due_on": today.isoformat(), field: True}).status_code
        == 422
    )
    beyond = (today + timedelta(days=59)).isoformat()
    assert post(path, therapist, recurrence | {"due_on": beyond}).status_code == 422
    mixed = {"text": TEXT, "due_on": today.isoformat(), "repeat_days": 2, "repeat_weeks": 2}
    assert post(path, therapist, mixed).status_code == 422
    assert not Exercise.objects.exists()

    actual = post(path, therapist, recurrence | {"due_on": today.isoformat()})
    assert actual.status_code == 201
    periods = sorted(
        get("/api/me/exercises", client).json()["items"], key=lambda item: item["due_on"]
    )
    assert [item["due_on"] for item in periods] == [
        (today + timedelta(days=offset * interval)).isoformat() for offset in range(3)
    ]
    assert periods[0]["id"] == actual.json()["id"]
    assert len({item["id"] for item in periods}) == 3
    assert get("/api/me/exercises", stranger).json()["count"] == 0
    middle = periods[1]["id"]
    result = Client().put(f"/api/me/exercises/{middle}", {"complete": True}, JSON, **bearer(client))
    assert result.status_code == 204
    assert [item["id"] for item in get(path, therapist).json()["items"] if item["complete"]] == [
        middle
    ]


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


def test_therapist_can_withdraw_only_a_pending_exercise_in_the_selected_session(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 1764, timedelta(hours=-2))
    other, _, other_booking = session(sign_in, 1766, timedelta(hours=-2))
    path = f"/api/therapist/exercises/{booking_id}"
    body = {"resource_id": "sleep-guide", "due_on": tehran_today().isoformat()}
    pending = post(path, therapist, body).json()["id"]
    completed = post(path, therapist, body).json()["id"]
    mine = f"/api/me/exercises/{pending}"
    completion = Client().put(
        f"/api/me/exercises/{completed}", {"complete": True}, JSON, **bearer(client)
    )
    assert completion.status_code == 204
    assert Client().delete(f"{path}/{pending}", **bearer(client)).status_code == 403
    assert Client().delete(f"{path}/{pending}", **bearer(other)).status_code == 404
    mismatched = f"/api/therapist/exercises/{other_booking}/{pending}"
    assert Client().delete(mismatched, **bearer(other)).status_code == 404
    assert Client().delete(f"{path}/{completed}", **bearer(therapist)).status_code == 409
    assert Client().delete(f"{path}/{pending}", **bearer(therapist)).status_code == 204
    assert Client().delete(f"{path}/{pending}", **bearer(therapist)).status_code == 404
    assert Client().put(mine, {"complete": True}, JSON, **bearer(client)).status_code == 404
    reminder = post(f"{mine}/calendar", client, {"at": "10:30", "minutes_before": 30})
    assert reminder.status_code == 404
    for url, actor in [
        (path, therapist),
        ("/api/me/exercises", client),
        ("/api/me/exercises/resources", client),
    ]:
        assert [item["id"] for item in get(url, actor).json()["items"]] == [completed]
    agenda = get(f"/api/me/planner/agenda?week={body['due_on']}", client).json()
    assert [item["id"] for item in agenda["exercises"]] == [completed]


def test_stopping_a_series_keeps_completed_past_and_unrelated_exercises(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, booking_id = session(sign_in, 1780, timedelta(hours=-2))
    outsider, _, other_booking = session(sign_in, 1782, timedelta(hours=-2))
    path = f"/api/therapist/exercises/{booking_id}"
    today = tehran_today()
    body = {"text": TEXT, "due_on": today.isoformat()}
    assert post(path, therapist, body | {"repeat_weeks": 4}).status_code == 201
    regular = post(path, therapist, body).json()["id"]
    assignments = get(path, therapist).json()["items"]
    dated = sorted(
        (row for row in assignments if row["id"] != regular), key=lambda row: row["due_on"]
    )
    series_id = dated[0]["series_id"]
    assert series_id and all(row["series_id"] == series_id for row in dated)
    assert next(row for row in assignments if row["id"] == regular)["series_id"] is None
    record = Exercise.objects.get(pk=dated[0]["id"])
    assert record.series_index and record.series_index != series_id
    assert series_id.encode() not in bytes(record.payload_ct)
    assert "series_id" not in get("/api/me/exercises", client).json()["items"][0]
    completed = dated[2]["id"]
    app = Client()
    response = app.put(f"/api/me/exercises/{completed}", {"complete": True}, JSON, **bearer(client))
    assert response.status_code == 204
    stop = f"{path}/series/{series_id}"
    stopping_time = at_tehran_time(today + timedelta(days=7), time(12))
    monkeypatch.setattr(timezone, "now", lambda: stopping_time)
    assert app.delete(stop, **bearer(client)).status_code == 403
    assert app.delete(stop, **bearer(outsider)).status_code == 404
    other_path = f"/api/therapist/exercises/{other_booking}/series/{series_id}"
    assert app.delete(other_path, **bearer(outsider)).status_code == 404
    assert app.delete(stop, **bearer(therapist)).status_code == 204
    assert app.delete(stop, **bearer(therapist)).status_code == 204
    kept = get("/api/me/exercises", client).json()["items"]
    assert {row["id"] for row in kept} == {dated[0]["id"], completed, regular}
    assert [row["id"] for row in kept if row["complete"]] == [completed]


def test_exercise_calendar_uses_a_generic_owner_only_event(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, booking = session(sign_in, 1760, timedelta(hours=-2))
    other = sign_in(make_phone(1762))
    assign = f"/api/therapist/exercises/{booking}"
    tomorrow = tehran_today() + timedelta(days=1)
    date = tomorrow.isoformat()
    entry = post(assign, therapist, {"text": TEXT, "due_on": date}).json()["id"]
    undated = post(assign, therapist, {"text": TEXT}).json()["id"]
    payload = {"at": "10:30", "minutes_before": 30}
    access = f"/api/me/exercises/{entry}"
    endpoint = f"{access}/calendar"
    assert post(endpoint, other, payload).status_code == 404
    assert post(endpoint, therapist, payload).status_code == 403
    assert post(f"/api/me/exercises/{undated}/calendar", client, payload).status_code == 409
    assert post(endpoint, client, payload | {"at": "25:30"}).status_code == 422
    response = post(endpoint, client, payload)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response["Content-Type"].startswith("text/calendar")
    assert response["Content-Disposition"] == 'attachment; filename="exercise-reminder.ics"'
    event = response.content.decode()
    start = at_tehran_time(tomorrow, time(10, 30)).astimezone(UTC)
    assert f"DTSTART:{start:%Y%m%dT%H%M%SZ}\r\n" in event
    assert "SUMMARY:Exercise reminder\r\n" in event and "TRIGGER:-PT30M\r\n" in event
    assert all(value not in event for value in (booking, entry, TEXT))
    uid = next(line for line in event.splitlines() if line.startswith("UID:"))
    assert uid in post(endpoint, client, payload | {"at": "09:30"}).content.decode()
    assert Client().put(access, {"complete": True}, JSON, **bearer(client)).status_code == 204
    assert post(endpoint, client, payload).status_code == 409
    assert Client().put(access, {"complete": False}, JSON, **bearer(client)).status_code == 204
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=1))
    assert post(endpoint, client, payload).status_code == 409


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


def test_exercise_deadlines_use_tehran_days(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, booking_id = session(sign_in, 978, timedelta(hours=-2))
    day = timezone.now().date() + timedelta(days=1)
    clock = datetime(day.year, day.month, day.day, 21, tzinfo=UTC)
    today = day + timedelta(days=1)
    monkeypatch.setattr("core.exercises.timezone.now", lambda: clock)
    path = f"/api/therapist/exercises/{booking_id}"
    for rejected in (today - timedelta(days=1), today + timedelta(days=61)):
        response = post(path, therapist, {"text": TEXT, "due_on": rejected.isoformat()})
        assert response.status_code == 422 and response.json() == {"detail": "bad_deadline"}

    assigned = post(path, therapist, {"text": TEXT, "due_on": today.isoformat()})
    assert assigned.status_code == 201
    entry_id = assigned.json()["id"]
    stored = Exercise.objects.get(pk=entry_id)
    assert today.isoformat().encode() not in bytes(stored.payload_ct)
    result = get("/api/me/exercises", client).json()["items"][0]
    assert result["due_on"] == today.isoformat() and result["overdue"] is False
    undated = post(path, therapist, {"text": TEXT})
    assert undated.status_code == 201
    legacy = next(
        item
        for item in get("/api/me/exercises", client).json()["items"]
        if item["id"] == undated.json()["id"]
    )
    assert legacy["due_on"] is None and legacy["overdue"] is False

    clock += timedelta(days=1)
    url = f"/api/me/exercises/{entry_id}"
    for completed in (True, False):
        assert Client().put(url, {"complete": completed}, JSON, **bearer(client)).status_code == 204
        readback = next(
            item for item in get(path, therapist).json()["items"] if item["id"] == entry_id
        )
        assert readback["due_on"] == today.isoformat() and readback["overdue"] is not completed
