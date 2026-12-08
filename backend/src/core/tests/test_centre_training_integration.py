from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, Account, Purpose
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
