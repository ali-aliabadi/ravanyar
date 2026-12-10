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


def test_reviewed_only_preference_is_private_and_compatible_with_old_clients(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(911)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(912)))
    therapist = bearer(sign_in(make_phone(913), role="therapist"))
    app = Client()
    topics = {"topics": ["stress"]}
    reviewed = topics | {"reviewed_only": True}

    assert app.put(PATH, topics, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == topics
    assert app.put(PATH, topics | {"reviewed_only": "true"}, JSON, **owner).status_code == 422
    assert app.put(PATH, reviewed, JSON, **therapist).status_code == 403
    assert app.put(PATH, reviewed, JSON, **owner).status_code == 204
    response = app.get(PATH, **owner)
    assert response.json() == reviewed and response["Cache-Control"] == "no-store"
    assert app.get(PATH, **other).json() == {"topics": []}
    account = Account.objects.get(phone_index=blind_index(phone))
    assert account.explore_topics_ct is not None
    assert b"reviewed_only" not in bytes(account.explore_topics_ct)

    assert app.put(PATH, {"topics": ["sleep"]}, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == {"topics": ["sleep"], "reviewed_only": True}
    assert app.put(PATH, {"topics": []}, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == {"topics": []}
    account.refresh_from_db()
    assert account.explore_topics_ct is None


def test_explore_dismissals_are_reversible_and_clear_with_preferences(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(908)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(909)))
    therapist = bearer(sign_in(make_phone(910), role="therapist"))
    app = Client()
    hidden = "/api/me/explore-dismissals"
    selection = {"resource": "sleep-guide", "dismissed": True}
    assert app.get(hidden, **owner).json() == []
    assert app.put(hidden, selection, JSON, **owner).status_code == 409
    assert app.put(PATH, {"topics": ["sleep"]}, JSON, **owner).status_code == 204
    assert app.put(hidden, selection | {"resource": "invented"}, JSON, **owner).status_code == 422
    assert (
        app.put(hidden, selection | {"resource": "mental-health"}, JSON, **owner).status_code == 409
    )
    assert app.put(hidden, selection, JSON, **therapist).status_code == 403
    assert app.get(hidden, **therapist).status_code == 403
    assert app.put(hidden, selection, JSON, **owner).status_code == 204
    assert app.put(hidden, selection, JSON, **owner).status_code == 204
    response = app.get(hidden, **owner)
    assert response.json() == ["sleep-guide"] and response["Cache-Control"] == "no-store"
    assert app.get(hidden, **other).json() == []
    assert "sleep-guide" in [item["id"] for item in app.get("/api/resources", **owner).json()]
    account = Account.objects.get(phone_index=blind_index(phone))
    assert account.explore_dismissals_ct is not None
    assert b"sleep-guide" not in bytes(account.explore_dismissals_ct)
    assert app.put(PATH, {"topics": ["stress", "sleep"]}, JSON, **owner).status_code == 204
    assert app.get(hidden, **owner).json() == ["sleep-guide"]
    assert app.put(hidden, selection | {"dismissed": False}, JSON, **owner).status_code == 204
    assert app.get(hidden, **owner).json() == []
    assert app.put(hidden, selection, JSON, **owner).status_code == 204
    assert app.put(PATH, {"topics": []}, JSON, **owner).status_code == 204
    account.refresh_from_db()
    assert account.explore_dismissals_ct is None
    assert app.get(hidden, **owner).json() == []
    assert app.put(PATH, {"topics": ["sleep"]}, JSON, **owner).status_code == 204
    assert app.put(hidden, selection, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    account.refresh_from_db()
    assert account.explore_dismissals_ct is None and account.wrapped_key is None
