from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, Account, Purpose, RecordProfileChange
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/record/profile"
JSON = "application/json"
EMPTY = {"goals": "", "background": "", "medications": ""}


def test_record_profile_is_private_and_can_be_cleared(sign_in: Callable[..., str]) -> None:
    app = Client()
    phone = make_phone(566)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(567)))
    therapist = bearer(sign_in(make_phone(568), role="therapist"))
    profile = {"goals": "هدف ساختگی", "background": "پیشینهٔ ساختگی", "medications": "نمونهٔ ساختگی"}
    assert app.get(PATH, **owner).json() == EMPTY
    rejected = app.put(PATH, profile | {"background": profile["background"] * 1000}, JSON, **owner)
    assert rejected.status_code == 422 and profile["background"] not in rejected.content.decode()
    assert app.put(PATH, profile, JSON, **owner).status_code == 204
    stored = Account.objects.get(phone_index=blind_index(phone))
    assert stored.record_profile_ct is not None
    assert all(value.encode() not in bytes(stored.record_profile_ct) for value in profile.values())
    opened = app.get(PATH, **owner)
    assert opened["Cache-Control"] == "no-store"
    assert opened.json() == profile
    assert app.get(PATH, **other).json() == EMPTY
    assert app.get(PATH, **therapist).status_code == 403
    assert app.put(PATH, profile, JSON, **therapist).status_code == 403
    assert AccessLog.objects.filter(actor=stored, purpose=Purpose.RECORD_PROFILE).count() == 1
    assert app.put(PATH, EMPTY, JSON, **owner).status_code == 204
    assert app.get(PATH, **owner).json() == EMPTY
    stored.refresh_from_db()
    assert stored.record_profile_ct is None

    assert app.put(PATH, profile, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    stored.refresh_from_db()
    assert stored.record_profile_ct is None and stored.wrapped_key is None


def test_record_profile_history_is_private_paginated_and_erased(
    sign_in: Callable[..., str],
) -> None:
    app = Client()
    phone = make_phone(1882)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(1883)))
    therapist = bearer(sign_in(make_phone(1884), role="therapist"))
    path = f"{PATH}/history"
    profile = EMPTY | {"goals": "Invented care goal", "medications": "Invented medication note"}
    assert app.get(path, **owner).json() == {"count": 0, "items": []}
    assert app.get(path).status_code == 401
    assert app.get(path, **therapist).status_code == 403
    assert app.put(PATH, profile, JSON, **owner).status_code == 204
    assert app.put(PATH, profile, JSON, **owner).status_code == 204
    changed = profile | {"background": "Invented background", "medications": ""}
    assert app.put(PATH, changed, JSON, **owner).status_code == 204

    account = Account.objects.get(phone_index=blind_index(phone))
    event = RecordProfileChange.objects.filter(owner=account).latest("changed_at")
    for plaintext in (b"medications", b"Invented", b"background"):
        assert plaintext not in bytes(event.fields_ct)
    audit = AccessLog.objects.filter(actor=account, subject=account, purpose=Purpose.RECORD_PROFILE)
    previous_reads = audit.count()
    response = app.get(path, **owner)
    assert response["Cache-Control"] == "no-store"
    assert response.json()["count"] == 2
    latest, initial = response.json()["items"]
    assert latest["id"] == str(event.pk) and latest["changed_at"]
    assert latest["cleared"] == {"background": False, "medications": True}
    assert initial["cleared"] == {"goals": False, "medications": False}
    assert "Invented" not in response.content.decode() and audit.count() == previous_reads + 1
    assert app.get(path, **other).json()["items"] == []

    for revision in range(19):
        assert app.put(PATH, changed | {"goals": str(revision)}, JSON, **owner).status_code == 204
    first_page = app.get(path, {"page": 1}, **owner).json()
    second_page = app.get(path, {"page": 2}, **owner).json()
    assert first_page["count"] == second_page["count"] == 21
    assert len(first_page["items"]) == 20 and second_page["items"] == [initial]

    assert app.put(PATH, EMPTY, JSON, **owner).status_code == 204
    assert app.get(path, **owner).json()["items"] == []
    assert not RecordProfileChange.objects.filter(owner=account).exists()
    assert app.put(PATH, profile, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    assert not RecordProfileChange.objects.filter(owner=account).exists()


def test_trusted_contact_is_private_and_erasable(sign_in: Callable[..., str]) -> None:
    app = Client()
    phone = make_phone(778)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(779)))
    therapist = bearer(sign_in(make_phone(780), role="therapist"))
    path = "/api/me/trusted-contact"
    fixture = {"number": "+۱۲۰۲۵۵۵۰۱۴۸"}
    assert app.get(path).status_code == 401
    assert app.get(path, **owner).json() == {"number": None}
    invalid = {"number": "tel:+12025550148;ext=2"}
    rejected = app.put(path, invalid, JSON, **owner)
    assert rejected.status_code == 422 and invalid["number"] not in rejected.content.decode()
    assert app.put(path, {"number": 12025550148}, JSON, **owner).status_code == 422
    assert app.put(path, fixture, JSON, **therapist).status_code == 403
    assert app.put(path, fixture, JSON, **owner).status_code == 204
    stored = Account.objects.get(phone_index=blind_index(phone))
    number = "+12025550148"
    assert stored.trusted_contact_ct and number.encode() not in bytes(stored.trusted_contact_ct)
    response = app.get(path, **owner)
    assert response["Cache-Control"] == "no-store" and response.json() == {"number": number}
    assert app.get(path, **other).json() == {"number": None}
    assert app.get(path, **therapist).status_code == 403
    assert AccessLog.objects.filter(actor=stored, purpose=Purpose.TRUSTED_CONTACT).count() == 1
    assert app.delete(path, **owner).status_code == 204
    assert app.get(path, **owner).json() == {"number": None}
    assert app.put(path, fixture, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    stored.refresh_from_db()
    assert stored.trusted_contact_ct is None and stored.wrapped_key is None
