from collections.abc import Callable
from datetime import date

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account, MoodCheckIn
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/journal/mood"
JSON = "application/json"


def test_mood_upsert_keeps_history_private(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = Client()
    phone = make_phone(605)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(606)))
    therapist = bearer(sign_in(make_phone(607), role="therapist"))
    day = date(2026, 12, 3)
    monkeypatch.setattr("core.mood.tehran_today", lambda: day)
    assert app.put(PATH, {"label": "calm"}, JSON, **owner).status_code == 204
    assert app.put(PATH, {"label": "hopeful"}, JSON, **owner).status_code == 204
    assert MoodCheckIn.objects.count() == 1
    subject = Account.objects.get(phone_index=blind_index(phone))
    record = MoodCheckIn.objects.get(owner=subject)
    assert bytes(record.label_ct) != b"hopeful"
    day = date(2026, 12, 4)
    assert app.put(PATH, {"label": "tired"}, JSON, **owner).status_code == 204
    assert app.put(PATH, {"label": "unknown"}, JSON, **owner).status_code == 422
    received = app.get(PATH, **owner)
    assert received["Cache-Control"] == "no-store"
    assert received.json() == {
        "today": "2026-12-04",
        "ending": "2026-12-04",
        "items": [
            {"day": "2026-12-04", "label": "tired"},
            {"day": "2026-12-03", "label": "hopeful"},
        ],
    }
    assert app.get(PATH, **other).json()["items"] == []
    assert app.get(PATH, **therapist).status_code == 403
    assert app.delete(f"{PATH}/2026-12-03", **other).status_code == 404
    assert app.delete(f"{PATH}/2026-12-03", **owner).status_code == 204
    assert MoodCheckIn.objects.count() == 1
    day = date(2026, 12, 18)
    assert app.get(PATH, **owner).json()["items"] == []
    previous = app.get(PATH, {"ending": "2026-12-04"}, **owner)
    assert previous.json()["items"] == [{"day": "2026-12-04", "label": "tired"}]
    assert app.delete("/api/me", **owner).status_code == 204
    assert not MoodCheckIn.objects.exists()
