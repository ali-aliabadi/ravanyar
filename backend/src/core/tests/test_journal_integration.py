from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import AccessLog, Account, JournalEntry, Purpose, Role
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ENDPOINT = "/api/me/journal"
JSON = "application/json"
BODY = "این یادداشت ساختگی برای آزمون دفترچه است."


def test_journal_owner_can_write_read_and_delete(sign_in: Callable[..., str]) -> None:
    app, owner = Client(), bearer(sign_in(make_phone(90)))
    created = app.post(ENDPOINT, {"body": BODY}, JSON, **owner)
    assert created.status_code == 201
    entry_id = created.json()["id"]
    url = f"{ENDPOINT}/{entry_id}"
    assert BODY.encode() not in bytes(JournalEntry.objects.get(pk=entry_id).body_ct)
    listed = app.get(ENDPOINT, **owner)
    assert listed.status_code == 200 and listed["Cache-Control"] == "no-store"
    assert listed.json()["items"] == [created.json()]
    opened = app.get(url, **owner)
    assert opened.status_code == 200 and opened["Cache-Control"] == "no-store"
    assert opened.json()["body"] == BODY
    assert AccessLog.objects.filter(purpose=Purpose.JOURNAL, decision="allowed").count() == 2
    assert app.delete(url, **owner).status_code == 204
    assert app.get(url, **owner).status_code == 404


def test_journal_denies_other_accounts(sign_in: Callable[..., str]) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(91)))
    stranger = bearer(sign_in(make_phone(92)))
    therapist = bearer(sign_in(make_phone(93), role="therapist"))
    admin_phone = make_phone(96)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    entry = app.post(ENDPOINT, {"body": BODY}, JSON, **owner).json()
    url = f"{ENDPOINT}/{entry['id']}"
    assert app.get(ENDPOINT, **stranger).json()["items"] == []
    assert app.get(url, **stranger).status_code == 404
    assert app.delete(url, **stranger).status_code == 404
    assert app.get(url, **therapist).status_code == 403
    assert app.get(url, **admin).status_code == 403
    assert app.get(url).status_code == 401
    assert app.get(url, **owner).json()["body"] == BODY


def test_journal_rejects_empty_text_without_echo(sign_in: Callable[..., str]) -> None:
    app, owner = Client(), bearer(sign_in(make_phone(94)))
    assert app.post(ENDPOINT, {"body": "  "}, JSON, **owner).status_code == 422
    invalid = app.post(ENDPOINT, {"body": BODY * 500}, JSON, **owner)
    assert invalid.status_code == 422
    assert BODY not in invalid.content.decode()
    assert app.post(ENDPOINT, r'{"body":"\ud800"}', JSON, **owner).status_code == 422


def test_recent_journal_windows_use_tehran_dates_and_owner_scope(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = Client()
    owner = sign_in(make_phone(1768))
    other = sign_in(make_phone(1769))
    today = tehran_today()
    now = at_tehran_time(today, time(12))
    monkeypatch.setattr(timezone, "now", lambda: now)

    def entry_at(moment: datetime, category: str, token: str) -> str:
        entry = app.post(
            ENDPOINT, {"body": BODY, "category": category}, JSON, **bearer(token)
        ).json()
        JournalEntry.objects.filter(pk=entry["id"]).update(created_at=moment)
        identity: str = entry["id"]
        return identity

    first = at_tehran_time(today - timedelta(days=6), time.min)
    boundary = entry_at(first, "work", owner)
    older = entry_at(first - timedelta(seconds=1), "work", owner)
    latest = entry_at(now, "sleep", owner)
    entry_at(now, "work", other)
    browse = f"{ENDPOINT}/browse"
    headers = bearer(owner)

    def entries(days: int, category: str | None = None) -> list[str]:
        response = app.post(browse, {"days": days, "category": category}, JSON, **headers)
        assert response.status_code == 200 and response["Cache-Control"] == "no-store"
        return [entry["id"] for entry in response.json()["items"]]

    assert entries(7) == [latest, boundary]
    assert entries(7, "work") == [boundary]
    assert entries(28, "work") == [boundary, older]
    assert entries(90) == [latest, boundary, older]
    assert app.post(browse, {"days": 365}, JSON, **headers).status_code == 422
    entry_at(first + timedelta(days=1), "work", owner)
    selected = {"day": (today - timedelta(days=6)).isoformat()}
    exact = app.post(browse, selected, JSON, **headers)
    assert exact["Cache-Control"] == "no-store"
    assert [row["id"] for row in exact.json()["items"]] == [boundary]
    assert BODY not in exact.content.decode()
    assert app.post(browse, selected | {"category": "sleep"}, JSON, **headers).json()["count"] == 0
    assert app.post(browse, selected, JSON, **bearer(other)).json()["count"] == 0
    assert app.post(browse, selected | {"days": 7}, JSON, **headers).status_code == 422
    assert app.post(browse, {"day": "9999-12-31"}, JSON, **headers).status_code == 422


def test_account_deletion_removes_journal(sign_in: Callable[..., str]) -> None:
    app, owner = Client(), bearer(sign_in(make_phone(95)))
    entry = app.post(ENDPOINT, {"body": BODY}, JSON, **owner).json()
    assert app.delete("/api/me", **owner).status_code == 204
    assert not JournalEntry.objects.filter(pk=entry["id"]).exists()


def test_journal_reminder_exports_discreet_bounded_calendar(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(836)))
    therapist = bearer(sign_in(make_phone(837), role="therapist"))
    created = app.post(ENDPOINT, {"body": BODY}, JSON, **owner).json()["id"]
    now = timezone.now().replace(hour=5, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: now)
    start = now.astimezone(UTC).date().isoformat()
    path = f"{ENDPOINT}/reminder"
    payload = {"start_on": start, "at": "20:15", "frequency": "daily"}
    assert app.post(path, payload, JSON).status_code == 401
    assert app.post(path, payload, JSON, **therapist).status_code == 403
    assert app.post(path, payload | {"at": "00:00"}, JSON, **owner).status_code == 409
    assert app.post(path, payload | {"frequency": "hourly"}, JSON, **owner).status_code == 422
    assert app.post(path, payload | {"start_on": "2099-01-01"}, JSON, **owner).status_code == 422
    for frequency, count in (("daily", 28), ("weekly", 8)):
        downloaded = app.post(path, payload | {"frequency": frequency}, JSON, **owner)
        assert downloaded.status_code == 200 and downloaded["Content-Type"].startswith(
            "text/calendar"
        )
        assert downloaded["Cache-Control"] == "no-store"
        assert downloaded["Content-Disposition"] == 'attachment; filename="reminder.ics"'
        calendar = downloaded.content.decode()
        assert f"DTSTART:{datetime.fromisoformat(start):%Y%m%d}T164500Z" in calendar
        assert f"RRULE:FREQ={frequency.upper()};COUNT={count}" in calendar
        assert "SUMMARY:Personal reminder" in calendar and "TRIGGER:PT0S" in calendar
        assert (
            created not in calendar and BODY not in calendar and "journal" not in calendar.lower()
        )
    assert JournalEntry.objects.count() == 1
