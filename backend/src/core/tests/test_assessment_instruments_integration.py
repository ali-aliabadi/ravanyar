from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account, Review, Role, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ADMIN = "/api/admin/assessment-instruments"
CATALOG = "/api/therapist/assessment-instruments"


def test_reference_requires_an_admin_review_and_an_approved_therapist(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(847)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    client = sign_in(make_phone(848))
    therapist = sign_in(make_phone(849), role="therapist")
    owner = Account.objects.get(phone_index=blind_index(make_phone(849)))
    profile = TherapistProfile.objects.create(account=owner, status=Review.SUBMITTED)
    content = {
        "name": "ابزار ساختگی",
        "edition": "نسخه آزمایشی",
        "publisher": "ناشر نمونه",
        "source_url": "https://example.test/assessment",
        "rights_reviewed": True,
    }
    assert get(ADMIN, client).status_code == 403
    assert get(CATALOG, client).status_code == 403
    assert get(CATALOG, therapist).status_code == 403
    assert post(ADMIN, therapist, content).status_code == 403
    assert post(ADMIN, admin, content | {"rights_reviewed": False}).status_code == 422
    invalid = content | {"source_url": "https://user:secret@example.test/assessment"}
    assert post(ADMIN, admin, invalid).status_code == 422
    created = post(ADMIN, admin, content)
    assert created.status_code == 201
    identity = created.json()["id"]
    profile.status = Review.APPROVED
    profile.save(update_fields=["status"])
    result = get(CATALOG, therapist)
    assert result["Cache-Control"] == "no-store"
    (item,) = result.json()["items"]
    assert item["id"] == identity and item["edition"] == content["edition"]
    assert item["reviewed_at"] and "rights_reviewed" not in item
    path = f"{ADMIN}/{identity}"
    assert Client().delete(path, **bearer(therapist)).status_code == 403
    assert Client().delete(path, **bearer(admin)).status_code == 204
    assert get(CATALOG, therapist).json()["items"] == []
    assert get(ADMIN, admin).json()["items"][0]["withdrawn_at"] is not None
    assert post(ADMIN, admin, content).json()["id"] == identity
    assert get(CATALOG, therapist).json()["items"][0]["id"] == identity
