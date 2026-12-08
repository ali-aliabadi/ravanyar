from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/explore-progress"
JSON = "application/json"


def test_resource_progress_remains_private_and_reversible(sign_in: Callable[..., str]) -> None:
    app = Client()
    number = make_phone(610)
    owner = bearer(sign_in(number))
    other = bearer(sign_in(make_phone(611)))
    therapist = bearer(sign_in(make_phone(612), role="therapist"))
    known = f"{PATH}/sleep-guide"
    assert app.get(PATH, **owner).json() == {"items": {}}
    assert app.put(f"{PATH}/unknown", {"complete": True}, JSON, **owner).status_code == 422
    assert (
        app.put(known, {"complete": False, "feedback": "helpful"}, JSON, **owner).status_code == 422
    )
    assert app.put(known, {"complete": True}, JSON, **owner).status_code == 204
    assert (
        app.put(known, {"complete": True, "feedback": "helpful"}, JSON, **owner).status_code == 204
    )
    stored = Account.objects.get(phone_index=blind_index(number))
    assert stored.reading_progress_ct is not None
    assert b"sleep-guide" not in bytes(stored.reading_progress_ct)
    assert b"helpful" not in bytes(stored.reading_progress_ct)
    opened = app.get(PATH, **owner)
    assert opened["Cache-Control"] == "no-store"
    assert opened.json() == {"items": {"sleep-guide": "helpful"}}
    assert app.get(PATH, **other).json() == {"items": {}}
    assert app.get(PATH, **therapist).status_code == 403
    assert app.put(known, {"complete": False}, JSON, **therapist).status_code == 403
    assert app.put(known, {"complete": True}, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == {"items": {"sleep-guide": None}}
    assert app.put(known, {"complete": False}, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == {"items": {}}
    stored.refresh_from_db()
    assert stored.reading_progress_ct is None
    assert app.put(known, {"complete": True}, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    stored.refresh_from_db()
    assert stored.reading_progress_ct is None
