from collections.abc import Callable
from datetime import date, time, timedelta

import pytest
from django.test import Client

from core import journal
from core.crypto import blind_index
from core.models import AccessLog, JournalEntry, Purpose
from core.planner_dates import at_tehran_time
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/journal"
JSON = "application/json"


def test_journal_categories_stay_private_when_viewing_and_filtering(
    sign_in: Callable[..., str],
) -> None:
    client, other = (sign_in(make_phone(number)) for number in (581, 582))
    note = post(PATH, client, {"body": "یادداشت ساختگی", "category": "relationships"})
    assert note.status_code == 201
    entry = note.json()["id"]
    stored = JournalEntry.objects.get(pk=entry)
    assert b"relationships" not in bytes(stored.category_ct or b"")
    assert stored.category_index == blind_index(f"journal-category:{stored.owner_id}:relationships")
    assert get(f"{PATH}/{entry}", client).json()["category"] == "relationships"
    assert post(PATH, client, {"body": "بدون دسته"}).status_code == 201
    assert get(PATH, client).json()["count"] == 2

    browse = f"{PATH}/browse"
    result = post(browse, client, {"category": "relationships"})
    assert result["Cache-Control"] == "no-store"
    assert result.json()["items"] == [note.json()]
    assert post(browse, other, {"category": "relationships"}).json()["items"] == []
    assert get(f"{PATH}/{entry}", other).status_code == 404

    app = Client()
    label = f"{PATH}/{entry}/category"
    assert app.put(label, {"category": "sleep"}, JSON, **bearer(other)).status_code == 404
    assert app.put(label, {"category": "sleep"}, JSON, **bearer(client)).status_code == 204
    assert post(browse, client, {"category": "relationships"}).json()["count"] == 0
    assert post(browse, client, {"category": "sleep"}).json()["count"] == 1
    assert app.put(label, {"category": None}, JSON, **bearer(client)).status_code == 204
    assert get(f"{PATH}/{entry}", client).json()["category"] is None
    stored.refresh_from_db()
    assert stored.category_ct is None and stored.category_index is None
    assert AccessLog.objects.filter(purpose=Purpose.JOURNAL, actor_id=stored.owner_id).exists()


def test_category_activity_uses_tehran_windows_and_only_the_current_owner(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    owner, other = (sign_in(make_phone(number)) for number in (949, 950))
    therapist = sign_in(make_phone(951), role="therapist")
    today = date(2026, 12, 8)
    monkeypatch.setattr(journal, "tehran_today", lambda: today)

    def entry(token: str, category: str | None, days_ago: int) -> str:
        body = {"body": "متن آزمایشی خصوصی", "category": category}
        identity = str(post(PATH, token, body).json()["id"])
        JournalEntry.objects.filter(pk=identity).update(
            created_at=at_tehran_time(today - timedelta(days=days_ago), time.min)
        )
        return identity

    first = entry(owner, "work", 27)
    entry(owner, "relationships", 28)
    entry(owner, "work", 7)
    entry(owner, "sleep", 6)
    entry(owner, None, 0)
    entry(owner, "other", -1)
    entry(other, "relationships", 1)
    activity = f"{PATH}/activity"
    app = Client()
    assert app.get(activity).status_code == 401
    assert get(activity, therapist).status_code == 403
    response = get(activity, owner)
    assert response["Cache-Control"] == "no-store"
    assert "متن آزمایشی".encode() not in response.content and first.encode() not in response.content
    windows = response.json()
    assert len(windows) == 4
    assert windows[0] == {
        "start_on": "2026-11-11",
        "end_on": "2026-11-17",
        "categories": {"work": 1, "relationships": 0, "sleep": 0, "other": 0},
        "uncategorized": 0,
    }
    assert sum(windows[1]["categories"].values()) == 0
    assert windows[2]["categories"]["work"] == 1
    assert windows[3] == {
        "start_on": "2026-12-02",
        "end_on": "2026-12-08",
        "categories": {"work": 0, "relationships": 0, "sleep": 1, "other": 0},
        "uncategorized": 1,
    }
    assert get(activity, other).json()[3]["categories"]["relationships"] == 1
    actor = JournalEntry.objects.get(pk=first).owner
    assert AccessLog.objects.filter(actor=actor, subject=actor, purpose=Purpose.JOURNAL).exists()
    assert (
        app.put(
            f"{PATH}/{first}/category", {"category": "sleep"}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    assert get(activity, owner).json()[0]["categories"]["sleep"] == 1
    assert app.delete(f"{PATH}/{first}", **bearer(owner)).status_code == 204
    assert sum(get(activity, owner).json()[0]["categories"].values()) == 0
