from collections.abc import Callable
from datetime import UTC, time, timedelta

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, Account, Purpose
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/child-centre-training"
JSON = "application/json"


def test_child_centre_completion_uses_current_scoring_and_stays_private(
    sign_in: Callable[..., str],
) -> None:
    learner_phone = make_phone(1002)
    learner = bearer(sign_in(learner_phone))
    other = bearer(sign_in(make_phone(1003), role="therapist"))
    admin_phone = make_phone(1004)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    app = Client()
    check = f"{PATH}/communication"
    answers = {"edition": "communication-1", "answers": ["a", "b"]}
    assert app.get(PATH).status_code == 401
    assert app.get(PATH, **admin).status_code == 403
    assert app.post(check, answers, JSON, **admin).status_code == 403
    assert (
        app.post(check, answers | {"edition": "communication-0"}, JSON, **learner).status_code
        == 422
    )
    assert app.post(check, answers | {"answers": ["a"]}, JSON, **learner).status_code == 422

    failed = app.post(check, answers | {"answers": ["b", "b"]}, JSON, **learner)
    assert failed.json() == {"score": 1, "total": 2, "completed_at": None}
    account = Account.objects.get(phone_index=blind_index(learner_phone))
    assert account.centre_training_ct is None
    passed = app.post(check, answers, JSON, **learner)
    assert passed.status_code == 200 and passed["Cache-Control"] == "no-store"
    result = passed.json()
    assert result["score"] == 2 and result["total"] == 2 and result["completed_at"]
    assert app.post(check, answers, JSON, **learner).json() == result
    account.refresh_from_db()
    assert account.centre_training_ct is not None
    assert b"communication" not in bytes(account.centre_training_ct)
    status = app.get(PATH, **learner)
    assert status["Cache-Control"] == "no-store"
    (saved,) = status.json()
    assert saved == {
        "module": "communication",
        "edition": "communication-1",
        "completed_at": result["completed_at"],
    }
    assert app.get(PATH, **other).json() == []
    assert app.delete(check, **other).status_code == 204
    assert app.get(PATH, **learner).json() == [saved]
    assert AccessLog.objects.filter(actor=account, subject=account, purpose=Purpose.CENTRE_TRAINING)
    assert app.delete(check, **learner).status_code == 204
    account.refresh_from_db()
    assert account.centre_training_ct is None
    assert app.post(check, answers, JSON, **learner).json()["completed_at"]
    assert app.delete("/api/me", **learner).status_code == 204
    account.refresh_from_db()
    assert account.centre_training_ct is None and account.wrapped_key is None


def test_staff_record_requires_both_current_editions_and_is_owner_only(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.centre_training import KEYS, Module

    learner = bearer(sign_in(make_phone(1005)))
    other = bearer(sign_in(make_phone(1006)))
    app = Client()
    record = f"{PATH}/record"
    assert app.get(record, **learner).status_code == 404
    optional = f"{PATH}/inclusive-play"
    ready = {"edition": "inclusive-play-1", "answers": ["b", "c"]}
    failed = app.post(optional, ready | {"answers": ["a", "c"]}, JSON, **learner)
    assert failed.json() == {"score": 1, "total": 2, "completed_at": None}
    assert app.post(optional, ready, JSON, **learner).json()["completed_at"]
    assert app.get(PATH, **learner).json()[0]["module"] == "inclusive-play"
    assert app.get(PATH, **other).json() == []
    assert app.get(record, **learner).status_code == 404
    communication = {"edition": "communication-1", "answers": ["a", "b"]}
    privacy = {"edition": "privacy-1", "answers": ["b", "a"]}
    first = app.post(f"{PATH}/communication", communication, JSON, **learner).json()
    assert app.get(record, **learner).status_code == 404
    second = app.post(f"{PATH}/privacy", privacy, JSON, **learner).json()
    issued = app.get(record, **learner)
    assert issued["Cache-Control"] == "no-store"
    proof = issued.json()
    assert set(proof) == {"modules", "completed_at"}
    assert proof["completed_at"] == max(first["completed_at"], second["completed_at"])
    assert [row["edition"] for row in proof["modules"]] == ["communication-1", "privacy-1"]
    assert app.delete(optional, **learner).status_code == 204
    assert app.get(record, **learner).json() == proof
    assert app.get(record, **other).status_code == 404
    assert app.delete(f"{PATH}/privacy", **learner).status_code == 204
    assert app.get(record, **learner).status_code == 404
    assert app.post(f"{PATH}/privacy", privacy, JSON, **learner).status_code == 200
    monkeypatch.setitem(KEYS, Module.PRIVACY, ("privacy-2", ("b", "a")))
    assert app.get(record, **learner).status_code == 404
    assert app.post(f"{PATH}/privacy", privacy, JSON, **learner).status_code == 422


def test_private_training_refresher_download_requires_a_current_record(
    sign_in: Callable[..., str],
) -> None:
    learner = bearer(sign_in(make_phone(1800)))
    other = bearer(sign_in(make_phone(1801)))
    app = Client()
    path = f"{PATH}/record/reminder"
    day = tehran_today() + timedelta(days=14)
    request = {"day": day.isoformat(), "at": "10:30"}
    assert app.post(path, request, JSON).status_code == 401
    assert app.post(path, request, JSON, **learner).status_code == 404
    for module, answers in (("communication", ["a", "b"]), ("privacy", ["b", "a"])):
        result = app.post(
            f"{PATH}/{module}", {"edition": f"{module}-1", "answers": answers}, JSON, **learner
        )
        assert result.status_code == 200 and result.json()["completed_at"]
    assert app.post(path, request, JSON, **other).status_code == 404
    assert app.post(path, request | {"at": "24:00"}, JSON, **learner).status_code == 422
    for offset in (-1, 61):
        value = (tehran_today() + timedelta(days=offset)).isoformat()
        assert app.post(path, request | {"day": value}, JSON, **learner).status_code == 422
    record = app.get(f"{PATH}/record", **learner).json()
    response = app.post(path, request, JSON, **learner)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="reminder.ics"'
    instant = at_tehran_time(day, time(10, 30)).astimezone(UTC)
    content = response.content.decode()
    assert f"DTSTART:{instant:%Y%m%dT%H%M%SZ}" in content
    assert "CLASS:PRIVATE" in content and "SUMMARY:Personal reminder" in content
    assert "TRIGGER:PT0S" in content
    for value in ("communication", "privacy", record["completed_at"]):
        assert value not in content
    assert app.get(f"{PATH}/record", **learner).json() == record
    assert app.delete(f"{PATH}/privacy", **learner).status_code == 204
    assert app.post(path, request, JSON, **learner).status_code == 404
