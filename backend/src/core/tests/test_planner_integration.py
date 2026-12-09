from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from core import planner
from core.crypto import blind_index
from core.models import Account, PersonalTask
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/planner/tasks"
JSON = "application/json"
TITLE = "کار ساختگی برای آزمون برنامه‌ریز"


def test_recent_overdue_excludes_other_accounts_and_completed_items(
    sign_in: Callable[..., str],
) -> None:
    phone, other_phone = make_phone(1815), make_phone(1816)
    owner, other = bearer(sign_in(phone)), bearer(sign_in(other_phone))
    account, outsider = [
        Account.objects.get(phone_index=blind_index(number)) for number in (phone, other_phone)
    ]
    today = tehran_today()
    previous = today - timedelta(days=1)
    start = at_tehran_time(today - timedelta(days=9), time.min)
    app = Client()
    with patch.object(timezone, "now", return_value=start):
        planner.create(account, "Outside", planner.Priority.NORMAL, today - timedelta(days=8))
        boundary = planner.create(
            account, "Boundary", planner.Priority.NORMAL, today - timedelta(days=7)
        )
        near = planner.create(account, "Near", planner.Priority.HIGH, previous)
        planner.create(account, "Today", planner.Priority.NORMAL, today)
        planner.create(account, "Undated", planner.Priority.NORMAL, None)
        planner.create(outsider, "Other", planner.Priority.NORMAL, previous)
        completed = [
            planner.create(account, "Done", planner.Priority.NORMAL, previous) for _ in range(21)
        ]
    for identity in completed:
        completion = app.put(f"{PATH}/{identity}/completion", {"complete": True}, JSON, **owner)
        assert completion.status_code == 204
    path = f"{PATH}/overdue"
    response = app.get(path, **owner)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert [row["id"] for row in response.json()["items"]] == [str(boundary), str(near)]
    assert response.json()["count"] == 2
    assert [row["title"] for row in app.get(path, **other).json()["items"]] == ["Other"]
    assert app.get(path).status_code == 401


def test_private_tasks_and_week_filter(sign_in: Callable[..., str]) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(551)))
    other = bearer(sign_in(make_phone(552)))
    therapist = bearer(sign_in(make_phone(553), role="therapist"))
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    date = (today + timedelta(days=2)).isoformat()
    create = {"title": TITLE, "priority": "high", "due_on": date}
    response = app.post(PATH, create, JSON, **owner)
    assert response.status_code == 201
    identity = response.json()["id"]
    item_path = f"{PATH}/{identity}"
    stored = PersonalTask.objects.get(pk=identity)
    assert TITLE.encode() not in bytes(stored.payload_ct)
    assert date.encode() not in bytes(stored.payload_ct)
    assert stored.day_index == blind_index(f"planner-day:{stored.owner_id}:{date}")
    assert app.post(PATH, {"title": "بدون مهلت"}, JSON, **owner).status_code == 201
    week = app.get(PATH, {"week": today.isoformat()}, **owner)
    assert week["Cache-Control"] == "no-store"
    assert week.json()["items"] == [
        create | {"id": identity, "complete": False, "series_id": None, "cadence": None}
    ]
    assert app.get(PATH, {"week": "9999-12-31"}, **owner).json()["items"] == []
    assert app.get(PATH, **owner).json()["count"] == 2
    assert app.get(PATH, **other).json()["count"] == 0
    assert app.get(PATH, **therapist).status_code == 403
    assert app.put(item_path, create, JSON, **other).status_code == 404
    assert app.delete(item_path, **other).status_code == 404

    completion = f"{item_path}/completion"
    assert app.put(completion, {"complete": True}, JSON, **owner).status_code == 204
    assert app.put(completion, {"complete": True}, JSON, **other).status_code == 404
    moved = create | {"priority": "normal", "due_on": (today + timedelta(days=8)).isoformat()}
    assert app.put(item_path, moved, JSON, **owner).status_code == 204
    assert app.get(PATH, {"week": today.isoformat()}, **owner).json()["count"] == 0
    new_week = app.get(PATH, {"week": moved["due_on"]}, **owner)
    assert new_week.json()["items"] == [
        moved | {"id": identity, "complete": True, "series_id": None, "cadence": None}
    ]
    assert app.delete(item_path, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    assert not PersonalTask.objects.exists()


def test_single_day_tasks_are_filtered_before_pagination(sign_in: Callable[..., str]) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(534)))
    other = bearer(sign_in(make_phone(535)))
    therapist = bearer(sign_in(make_phone(536), role="therapist"))
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    day, tomorrow = (today + timedelta(days=offset) for offset in (0, 1))
    selected = {"day": day.isoformat()}
    for date in (day, tomorrow, None):
        body = {"title": TITLE, "due_on": date.isoformat() if date else None}
        assert app.post(PATH, body, JSON, **owner).status_code == 201
    for offset in range(20):
        body = {"title": f"کار ساختگی {offset}", "due_on": day.isoformat()}
        assert app.post(PATH, body, JSON, **owner).status_code == 201
    response = app.get(PATH, selected, **owner)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response.json()["count"] == 21
    assert len(response.json()["items"]) == 20
    assert {task["due_on"] for task in response.json()["items"]} == {day.isoformat()}
    assert [
        task["title"] for task in app.get(PATH, selected | {"page": 2}, **owner).json()["items"]
    ] == [TITLE]
    assert app.get(PATH, selected, **other).json()["count"] == 0
    assert app.get(PATH, selected, **therapist).status_code == 403
    assert app.get(PATH, selected | {"week": day.isoformat()}, **owner).status_code == 422


def test_today_reminder_contains_only_the_owners_unfinished_due_state(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = Client()
    now = datetime(2030, 1, 2, 21, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: now)
    owner = bearer(sign_in(make_phone(537)))
    other = bearer(sign_in(make_phone(538)))
    therapist = bearer(sign_in(make_phone(539), role="therapist"))
    reminder = "/api/me/planner/today-reminder"
    assert app.get(reminder, **therapist).status_code == 403
    assert app.get(reminder, **owner).json() == {"due": False}
    older = app.post(PATH, {"title": TITLE, "due_on": "2030-01-03"}, JSON, **owner).json()["id"]
    app.post(PATH, {"title": TITLE, "due_on": "2030-01-05"}, JSON, **owner)
    app.post(PATH, {"title": TITLE}, JSON, **owner)
    response = app.get(reminder, **owner)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response.json() == {"due": True}
    assert app.get(reminder, **other).json() == {"due": False}
    change = f"{PATH}/{older}/completion"
    assert app.put(change, {"complete": True}, JSON, **owner).status_code == 204
    assert app.get(reminder, **owner).json() == {"due": False}
    assert app.put(change, {"complete": False}, JSON, **owner).status_code == 204
    now += timedelta(days=1)
    assert app.get(reminder, **owner).json() == {"due": False}


def test_weekly_occurrences_keep_individual_completion_and_stop_safely(
    sign_in: Callable[..., str],
) -> None:
    app = Client()
    owner, other = [bearer(sign_in(make_phone(number))) for number in (554, 555)]
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    content = {"title": TITLE, "weeks": 3, "due_on": today.isoformat()}
    assert app.post(PATH, content | {"weeks": 9}, JSON, **owner).status_code == 422
    assert app.post(PATH, content | {"due_on": None}, JSON, **owner).status_code == 422
    far = (today + timedelta(days=50)).isoformat()
    assert app.post(PATH, content | {"due_on": far}, JSON, **owner).status_code == 422
    assert not PersonalTask.objects.exists()
    assert app.post(PATH, content, JSON, **owner).status_code == 201
    occurrences = sorted(app.get(PATH, **owner).json()["items"], key=lambda item: item["due_on"])
    assert [row["due_on"] for row in occurrences] == [
        (today + timedelta(weeks=n)).isoformat() for n in range(3)
    ]
    assert len({row["series_id"] for row in occurrences}) == 1
    series = occurrences[0]["series_id"]
    completion = f"{PATH}/{occurrences[1]['id']}/completion"
    stop = f"/api/me/planner/series/{series}"
    progress = f"{stop}/progress"
    initial = app.get(progress, **owner)
    assert initial.status_code == 200 and initial["Cache-Control"] == "no-store"
    assert initial.json() == {"completed": 0, "total": 3}
    assert app.get(progress, **other).status_code == 404
    assert app.put(completion, {"complete": True}, JSON, **owner).status_code == 204
    assert app.get(progress, **owner).json() == {"completed": 1, "total": 3}
    edit = {"title": "برنامهٔ نمونهٔ بازبینی‌شده", "priority": "high"}
    assert app.put(stop, edit, JSON, **other).status_code == 404
    updated = app.put(stop, edit, JSON, **owner)
    assert updated.status_code == 204 and updated["Cache-Control"] == "no-store"
    edited = sorted(app.get(PATH, **owner).json()["items"], key=lambda item: item["due_on"])
    assert [entry["id"] for entry in edited] == [entry["id"] for entry in occurrences]
    assert edited[1] == occurrences[1] | {"complete": True}
    assert edited[0] == occurrences[0] | edit and edited[2] == occurrences[2] | edit
    assert app.get(progress, **owner).json() == {"completed": 1, "total": 3}
    assert app.delete(stop, **other).status_code == 404
    assert app.delete(stop, **owner).status_code == 204
    remaining = app.get(PATH, **owner).json()["items"]
    assert [(row["id"], row["complete"]) for row in remaining] == [(occurrences[1]["id"], True)]
    assert app.get(progress, **owner).json() == {"completed": 1, "total": 1}
    assert app.put(stop, edit, JSON, **owner).status_code == 409
    assert app.delete(f"{PATH}/{occurrences[1]['id']}", **owner).status_code == 204
    assert app.get(progress, **owner).status_code == 404


def test_daily_occurrences_respect_the_window_and_keep_their_cadence(
    sign_in: Callable[..., str],
) -> None:
    app = Client()
    owner, other = [bearer(sign_in(make_phone(number))) for number in (722, 723)]
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    content = {"title": TITLE, "days": 4, "due_on": today.isoformat()}
    assert app.post(PATH, content | {"weeks": 2}, JSON, **owner).status_code == 422
    assert app.post(PATH, content | {"due_on": None}, JSON, **owner).status_code == 422
    last = (today + timedelta(days=59)).isoformat()
    assert app.post(PATH, content | {"due_on": last}, JSON, **owner).status_code == 422
    assert not PersonalTask.objects.exists()
    assert app.post(PATH, content, JSON, **owner).status_code == 201
    entries = app.get(PATH, {"week": today.isoformat()}, **owner).json()["items"]
    assert [row["due_on"] for row in entries] == [
        (today + timedelta(days=offset)).isoformat() for offset in range(4)
    ]
    assert {entry["cadence"] for entry in entries} == {"daily"}
    assert len({entry["series_id"] for entry in entries}) == 1
    path = f"{PATH}/{entries[1]['id']}"
    assert (
        app.put(
            path, {"title": "ویرایش ساختگی", "due_on": entries[1]["due_on"]}, JSON, **owner
        ).status_code
        == 204
    )
    assert app.put(f"{path}/completion", {"complete": True}, JSON, **owner).status_code == 204
    stop = f"/api/me/planner/series/{entries[1]['series_id']}"
    assert app.delete(stop, **other).status_code == 404
    assert app.delete(stop, **owner).status_code == 204
    (retained,) = app.get(PATH, **owner).json()["items"]
    assert (retained["id"], retained["complete"], retained["cadence"]) == (
        entries[1]["id"],
        True,
        "daily",
    )


def test_planner_calendar_exports_only_a_private_reminder(sign_in: Callable[..., str]) -> None:
    app = Client()
    owner, other = [bearer(sign_in(make_phone(number))) for number in (724, 725)]
    tehran = ZoneInfo("Asia/Tehran")
    day = timezone.localdate(timezone=tehran) + timedelta(days=2)
    task = app.post(PATH, {"title": TITLE, "due_on": day.isoformat()}, JSON, **owner).json()["id"]
    access = f"{PATH}/{task}/calendar"
    data = {"at": "09:30", "minutes_before": 15}
    assert app.post(access, data, JSON, **other).status_code == 404
    assert app.post(access, data | {"at": "25:00"}, JSON, **owner).status_code == 422
    export = app.post(access, data, JSON, **owner)
    assert export.status_code == 200
    assert export["Cache-Control"] == "no-store"
    assert export["Content-Disposition"] == 'attachment; filename="reminder.ics"'
    result = export.content.decode()
    start = datetime.combine(day, time(9, 30), tzinfo=tehran).astimezone(UTC)
    assert f"DTSTART:{start:%Y%m%dT%H%M%SZ}\r\n" in result
    assert "SUMMARY:Planner reminder\r\n" in result and "TRIGGER:-PT15M\r\n" in result
    assert TITLE not in result
    assert (
        app.put(f"{PATH}/{task}/completion", {"complete": True}, JSON, **owner).status_code == 204
    )
    assert app.post(access, data, JSON, **owner).status_code == 409
    undated = app.post(PATH, {"title": TITLE}, JSON, **owner).json()["id"]
    assert app.post(f"{PATH}/{undated}/calendar", data, JSON, **owner).status_code == 409


def test_series_calendar_exports_only_incomplete_future_occurrences(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = Client()
    owner, other = [bearer(sign_in(make_phone(number))) for number in (726, 727)]
    tehran = ZoneInfo("Asia/Tehran")
    today = timezone.localdate(timezone=tehran)
    monkeypatch.setattr(timezone, "now", lambda: datetime.combine(today, time(12), tzinfo=tehran))
    content = {"title": TITLE, "days": 4, "due_on": today.isoformat()}
    assert app.post(PATH, content, JSON, **owner).status_code == 201
    entries = sorted(app.get(PATH, **owner).json()["items"], key=lambda item: item["due_on"])
    complete = {"complete": True}
    assert (
        app.put(f"{PATH}/{entries[1]['id']}/completion", complete, JSON, **owner).status_code == 204
    )
    series = f"/api/me/planner/series/{entries[0]['series_id']}"
    export = f"{series}/calendar"
    payload = {"at": "09:30", "minutes_before": 15}
    assert app.post(export, payload, JSON, **other).status_code == 404
    result = app.post(export, payload, JSON, **owner)
    assert result.status_code == 200 and result["Cache-Control"] == "no-store"
    assert result["Content-Disposition"] == 'attachment; filename="plan-reminders.ics"'
    ics = result.content.decode()
    assert ics.count("BEGIN:VCALENDAR\r\n") == 1
    assert ics.count("BEGIN:VEVENT\r\n") == 2
    assert ics.count("TRIGGER:-PT15M\r\n") == 2
    assert TITLE not in ics
    assert all(entry["id"] not in ics for entry in entries[:2])
    for entry in entries[2:]:
        local = datetime.fromisoformat(f"{entry['due_on']}T09:30").replace(tzinfo=tehran)
        utc = local.astimezone(UTC)
        assert f"UID:{entry['id']}@planner.invalid\r\n" in ics
        assert f"DTSTART:{utc:%Y%m%dT%H%M%SZ}\r\n" in ics
    monkeypatch.setattr(
        timezone,
        "now",
        lambda: datetime.combine(today + timedelta(days=1), time(12), tzinfo=tehran),
    )
    changes = {"title": "نسخهٔ تازهٔ برنامه", "priority": "high"}
    assert app.put(series, changes, JSON, **owner).status_code == 204
    updated = sorted(app.get(PATH, **owner).json()["items"], key=lambda item: item["due_on"])
    assert updated == [
        entries[0],
        entries[1] | complete,
        entries[2] | changes,
        entries[3] | changes,
    ]
    assert app.delete(series, **owner).status_code == 204
    assert app.post(export, payload, JSON, **owner).status_code == 409
