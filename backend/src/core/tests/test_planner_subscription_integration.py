from base64 import b64encode
from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, PlannerSubscription, Purpose
from core.planner_dates import tehran_today
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
MANAGE = "/api/me/planner/calendar-subscription"
FEED = "/api/planner/calendar.ics"
TASKS = "/api/me/planner/tasks"
CONSENT = {"version": "planner-calendar-1"}
JSON = "application/json"


def _basic(password: str) -> dict[str, str]:
    encoded = b64encode(f"planner:{password}".encode()).decode()
    return {"Authorization": f"Basic {encoded}"}


def test_calendar_opt_in_and_password_lifecycle(sign_in: Callable[..., str]) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(1841)))
    other = bearer(sign_in(make_phone(1842)))
    therapist = bearer(sign_in(make_phone(1843), role="therapist"))
    assert app.get(MANAGE, **owner).json() == {"active": False, **CONSENT}
    assert app.post(MANAGE, {"version": "old"}, JSON, **owner).status_code == 422
    assert app.post(MANAGE, CONSENT, JSON, **therapist).status_code == 403
    assert not PlannerSubscription.objects.exists()
    missing = app.get(FEED)
    assert missing.status_code == 401 and missing["Cache-Control"] == "no-store"
    assert missing["WWW-Authenticate"].startswith("Basic ")
    assert app.get(FEED, **owner).status_code == 401
    assert app.get(FEED, HTTP_AUTHORIZATION="Basic @@@").status_code == 401

    created = app.post(MANAGE, CONSENT, JSON, **owner)
    assert created.status_code == 200 and created["Cache-Control"] == "no-store"
    secret = created.json()["password"]
    stored = PlannerSubscription.objects.get()
    assert stored.password_index == blind_index(f"planner-calendar:{secret}")
    assert stored.version == CONSENT["version"]
    assert app.get(MANAGE, **owner).json() == {"active": True, **CONSENT}
    assert app.get(MANAGE, **other).json() == {"active": False, **CONSENT}
    assert app.delete(MANAGE, **other).status_code == 204
    credentials = _basic(secret)
    assert app.get(MANAGE, headers=credentials).status_code == 401
    empty = app.get(FEED, headers=credentials)
    assert empty.status_code == 200 and empty["Cache-Control"] == "no-store"
    assert b"BEGIN:VCALENDAR" in empty.content and b"BEGIN:VEVENT" not in empty.content

    rotated = app.post(MANAGE, CONSENT, JSON, **owner).json()["password"]
    assert app.get(FEED, headers=credentials).status_code == 401
    assert app.get(FEED, headers=_basic(rotated)).status_code == 200
    assert app.delete(MANAGE, **owner).status_code == 204
    assert app.get(FEED, headers=_basic(rotated)).status_code == 401
    replaced = app.post(MANAGE, CONSENT, JSON, **owner).json()["password"]
    assert app.post("/api/me/consents/privacy/withdraw", **owner).status_code == 204
    assert app.get(FEED, headers=_basic(replaced)).status_code == 401
    assert not PlannerSubscription.objects.exists()
    erased = bearer(sign_in(make_phone(1847)))
    removed = app.post(MANAGE, CONSENT, JSON, **erased).json()["password"]
    assert app.delete("/api/me", **erased).status_code == 204
    assert app.get(FEED, headers=_basic(removed)).status_code == 401
    assert not PlannerSubscription.objects.exists()


def test_calendar_refresh_exports_only_pending_deadline_dates(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 1844, -timedelta(days=1))
    app = Client()
    owner, other = bearer(client), sign_in(make_phone(1846))
    today = tehran_today()
    day, next_day, other_day, outside = (today + timedelta(days=n) for n in (1, 2, 3, 30))

    def task(when: str | None, token: str) -> str:
        response = app.post(
            TASKS, {"title": "Private test title", "due_on": when}, JSON, **bearer(token)
        )
        assert response.status_code == 201
        return str(response.json()["id"])

    first = task(day.isoformat(), client)
    second = task(day.isoformat(), client)
    task(outside.isoformat(), client)
    task(None, client)
    task(other_day.isoformat(), other)
    exercise = app.post(
        f"/api/therapist/exercises/{booking_id}",
        {"text": "Private exercise text", "due_on": next_day.isoformat()},
        JSON,
        **bearer(therapist),
    )
    assert exercise.status_code == 201

    password = app.post(MANAGE, CONSENT, JSON, **owner).json()["password"]
    account = PlannerSubscription.objects.get().owner
    audit = AccessLog.objects.filter(purpose=Purpose.PLANNER, actor=account, subject=account)
    previous_reads = audit.count()
    response = app.get(FEED, headers=_basic(password))
    assert response.status_code == 200 and response["Content-Type"].startswith("text/calendar")
    assert audit.count() == previous_reads + 1
    lines = response.content.decode().splitlines()
    assert [line for line in lines if line.startswith("DTSTART")] == [
        f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
        f"DTSTART;VALUE=DATE:{next_day:%Y%m%d}",
    ]
    assert lines.count("SUMMARY:Planner reminder") == 2
    for private in (
        "Private test title",
        "Private exercise text",
        "VALARM",
        str(booking_id),
        first,
    ):
        assert private not in response.content.decode()
    assert app.get(FEED, headers=_basic(password)).content == response.content

    for identity in (first, second):
        assert (
            app.put(f"{TASKS}/{identity}/completion", {"complete": True}, JSON, **owner).status_code
            == 204
        )
    refreshed = app.get(FEED, headers=_basic(password)).content.decode().splitlines()
    assert f"DTSTART;VALUE=DATE:{day:%Y%m%d}" not in refreshed
    assert f"DTSTART;VALUE=DATE:{next_day:%Y%m%d}" in refreshed
