from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, Account, Purpose
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/explore-preferences"
JSON = "application/json"


def test_explore_topics_are_explicit_private_and_clearable(sign_in: Callable[..., str]) -> None:
    phone = make_phone(491)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(492)))
    therapist = bearer(sign_in(make_phone(493), role="therapist"))
    app = Client()
    initial = app.get(PATH, **owner)
    assert initial.json() == {"topics": []} and initial["Cache-Control"] == "no-store"
    assert app.put(PATH, {"topics": ["low-mood"]}, JSON, **owner).status_code == 422
    assert app.put(PATH, {"topics": ["sleep"] * 4}, JSON, **owner).status_code == 422
    saved = app.put(PATH, {"topics": ["sleep", "stress", "sleep"]}, JSON, **owner)
    assert saved.status_code == 204 and saved["Cache-Control"] == "no-store"
    account = Account.objects.get(phone_index=blind_index(phone))
    assert account.explore_topics_ct is not None
    assert b"sleep" not in bytes(account.explore_topics_ct)
    assert app.get(PATH, **owner).json() == {"topics": ["sleep", "stress"]}
    assert app.get(PATH, **other).json() == {"topics": []}
    assert app.get(PATH, **therapist).status_code == 403
    assert app.put(PATH, {"topics": ["sleep"]}, JSON, **therapist).status_code == 403
    assert AccessLog.objects.filter(actor=account, purpose=Purpose.EXPLORE).count() == 1
    assert app.put(PATH, {"topics": []}, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == {"topics": []}
    account.refresh_from_db()
    assert account.explore_topics_ct is None

    assert app.put(PATH, {"topics": ["sleep"]}, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    account.refresh_from_db()
    assert account.explore_topics_ct is None and account.wrapped_key is None
