from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, Account, Purpose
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
