from collections.abc import Callable
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import PersonalTask
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/planner/tasks"
JSON = "application/json"
TITLE = "کار ساختگی برای آزمون برنامه‌ریز"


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
    assert week.json()["items"] == [create | {"id": identity, "complete": False}]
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
    assert new_week.json()["items"] == [moved | {"id": identity, "complete": True}]
    assert app.delete(item_path, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    assert not PersonalTask.objects.exists()
