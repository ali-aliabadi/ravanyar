from collections.abc import Callable
from datetime import datetime, time, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import seal
from core.crypto import aad, blind_index
from core.models import Account
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/planner/reminder"
JSON = "application/json"


def test_daily_reminder_time_dismissal_and_account_scope(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, another_tab = Client(), Client()
    phone = make_phone(1866)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(1867)))
    therapist = bearer(sign_in(make_phone(1868), role="therapist"))
    day = tehran_today()
    tomorrow = day + timedelta(days=1)
    scheduled = at_tehran_time(day, time(9, 30))
    now = scheduled - timedelta(seconds=1)
    monkeypatch.setattr(timezone, "now", lambda: now)

    assert app.get(PATH).status_code == 401
    assert app.get(PATH, **therapist).status_code == 403
    assert app.put(PATH, {"at": "24:00"}, JSON, **owner).status_code == 422
    assert app.get(PATH, **owner).json()["at"] is None
    for due_on in (day, tomorrow):
        task = {"title": "Invented private planner task", "due_on": due_on.isoformat()}
        assert app.post("/api/me/planner/tasks", task, JSON, **owner).status_code == 201
    assert app.put(PATH, {"at": "09:30"}, JSON, **owner).status_code == 204
    stored = Account.objects.get(phone_index=blind_index(phone)).planner_reminder_ct
    assert stored and b"09:30" not in bytes(stored)
    assert another_tab.get(PATH, **owner).json()["at"] == "09:30"
    assert app.get(PATH, **other).json()["at"] is None

    query = {"include_due": True}
    before = app.get(PATH, query, **owner)
    assert before["Cache-Control"] == "no-store"
    assert before.json()["due"] is False
    assert datetime.fromisoformat(before.json()["check_at"]) == scheduled
    assert app.get("/api/me/planner/today-reminder", **owner).json() == {"due": True}

    now = scheduled
    ready = app.get(PATH, query, **owner).json()
    assert ready["due"] is True
    assert datetime.fromisoformat(ready["check_at"]) == at_tehran_time(tomorrow, time.min)
    assert "Invented private" not in str(ready)
    assert app.post(f"{PATH}/dismiss", {"day": day.isoformat()}, JSON, **owner).status_code == 204
    assert another_tab.get(PATH, query, **owner).json()["due"] is False

    now = at_tehran_time(tomorrow, time.min)
    after_midnight = another_tab.get(PATH, query, **owner).json()
    next_reminder = at_tehran_time(tomorrow, time(9, 30))
    assert after_midnight["due"] is False
    assert datetime.fromisoformat(after_midnight["check_at"]) == next_reminder
    now = next_reminder
    assert app.post(f"{PATH}/dismiss", {"day": day.isoformat()}, JSON, **owner).status_code == 204
    assert another_tab.get(PATH, query, **owner).json()["due"] is True

    assert app.put(PATH, {"at": None}, JSON, **owner).status_code == 204
    assert Account.objects.get(phone_index=blind_index(phone)).planner_reminder_ct is None
    disabled = another_tab.get(PATH, query, **owner).json()
    assert disabled["at"] is None and disabled["due"] is False and disabled["check_at"] is None


def test_reminder_selects_tehran_weekdays_and_preserves_a_legacy_update(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = Client()
    phone = make_phone(1869)
    owner = bearer(sign_in(phone))
    today = tehran_today()
    first = today + timedelta(days=1)
    later = today + timedelta(days=3)
    now = at_tehran_time(today, time(10))
    monkeypatch.setattr(timezone, "now", lambda: now)
    query = {"include_due": True}

    account = Account.objects.get(phone_index=blind_index(phone))
    account.planner_reminder_ct = seal(
        account,
        aad("core_account", "planner_reminder", account.pk),
        b'{"at":"09:00","dismissed_on":null}',
    )
    account.save(update_fields=["planner_reminder_ct"])
    for due_on in (today, first, later):
        task = {"title": "Invented private deadline", "due_on": due_on.isoformat()}
        assert app.post("/api/me/planner/tasks", task, JSON, **owner).status_code == 201
    legacy = app.get(PATH, query, **owner).json()
    assert legacy["due"] is True and "weekdays" not in legacy

    for bad_days in ([], [7], [True], ["1"]):
        invalid = app.put(PATH, {"at": "09:30", "weekdays": bad_days}, JSON, **owner)
        assert invalid.status_code == 422
    weekdays = [first.weekday(), later.weekday()]
    assert app.put(PATH, {"at": "09:30", "weekdays": weekdays}, JSON, **owner).status_code == 204
    skipped = app.get(PATH, query, **owner).json()
    assert skipped["due"] is False and skipped["weekdays"] == sorted(weekdays)
    assert datetime.fromisoformat(skipped["check_at"]) == at_tehran_time(first, time(9, 30))

    assert app.put(PATH, {"at": "08:00"}, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json()["weekdays"] == sorted(weekdays)
    now = at_tehran_time(first, time(8))
    ready = app.get(PATH, query, **owner).json()
    assert ready["due"] is True
    assert datetime.fromisoformat(ready["check_at"]) == at_tehran_time(
        first + timedelta(days=1), time.min
    )
    assert app.post(f"{PATH}/dismiss", {"day": first.isoformat()}, JSON, **owner).status_code == 204
    dismissed = app.get(PATH, query, **owner).json()
    assert dismissed["due"] is False and dismissed["weekdays"] == sorted(weekdays)
    assert datetime.fromisoformat(dismissed["check_at"]) == at_tehran_time(later, time(8))

    now = at_tehran_time(later, time(8))
    assert app.get(PATH, query, **owner).json()["due"] is True
    own_day = {"at": "08:00", "weekdays": [later.weekday()]}
    assert app.put(PATH, own_day, JSON, **owner).status_code == 204
    assert app.post(f"{PATH}/dismiss", {"day": later.isoformat()}, JSON, **owner).status_code == 204
    next_week = at_tehran_time(later + timedelta(days=7), time(8))
    assert datetime.fromisoformat(app.get(PATH, query, **owner).json()["check_at"]) == next_week
    assert app.put(PATH, {"at": "08:00", "weekdays": None}, JSON, **owner).status_code == 204
    assert "weekdays" not in app.get(PATH, **owner).json()
