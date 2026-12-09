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


def test_catalog_filters_reviewed_references_without_retagging_legacy_editions(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(851)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    therapist_phone = make_phone(852)
    therapist = sign_in(therapist_phone, role="therapist")
    owner = Account.objects.get(phone_index=blind_index(therapist_phone))
    TherapistProfile.objects.create(account=owner, status=Review.APPROVED)

    content = {
        "name": "Synthetic reference",
        "edition": "1",
        "publisher": "Example publisher",
        "source_url": "https://example.test/assessment",
        "rights_reviewed": True,
    }
    legacy_id = post(ADMIN, admin, content).json()["id"]
    tagged = content | {"edition": "2", "purpose": "interests", "age_group": "adolescents"}
    tagged_id = post(ADMIN, admin, tagged).json()["id"]
    adult_id = post(ADMIN, admin, tagged | {"edition": "3", "age_group": "adults"}).json()["id"]
    assert post(ADMIN, admin, tagged | {"purpose": "unknown"}).status_code == 422
    assert get(f"{CATALOG}?age_group=unknown", therapist).status_code == 422

    assert post(ADMIN, admin, content | {"edition": "2"}).json()["id"] == tagged_id
    all_items = get(CATALOG, therapist).json()["items"]
    assert [item["id"] for item in all_items] == [legacy_id, tagged_id, adult_id]
    assert all_items[0]["purpose"] == all_items[0]["age_group"] == "unspecified"
    assert all_items[1]["purpose"] == "interests"
    assert all_items[1]["age_group"] == "adolescents"

    by_purpose = get(f"{CATALOG}?purpose=interests", therapist).json()
    assert by_purpose["count"] == 2
    both = get(f"{CATALOG}?purpose=interests&age_group=adolescents", therapist).json()
    assert [item["id"] for item in both["items"]] == [tagged_id]
    assert Client().delete(f"{ADMIN}/{tagged_id}", **bearer(admin)).status_code == 204
    assert get(f"{CATALOG}?age_group=adolescents", therapist).json()["count"] == 0
    assert post(ADMIN, admin, tagged | {"purpose": "unspecified"}).json()["id"] == tagged_id
    assert get(f"{CATALOG}?purpose=interests", therapist).json()["count"] == 1


def test_staff_can_update_edition_evidence_separately_from_the_source(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(1791)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    clinician_phone = make_phone(1792)
    clinician = sign_in(clinician_phone, role="therapist")
    profile = Account.objects.get(phone_index=blind_index(clinician_phone))
    TherapistProfile.objects.create(account=profile, status=Review.APPROVED)

    reference: dict[str, object] = {
        "name": "Synthetic evidence reference",
        "edition": "1",
        "publisher": "Synthetic publisher",
        "source_url": "https://example.test/manual",
        "rights_reviewed": True,
    }
    evidence = {
        "source_url": "https://example.test/evidence",
        "population": "Synthetic validation population",
        "interpretation": "Synthetic interpretation guidance",
    }

    def registered() -> dict[str, object]:
        item: dict[str, object] = get(CATALOG, clinician).json()["items"][0]
        return item

    assert post(ADMIN, admin, reference).status_code == 201
    assert registered()["evidence"] is None
    assert registered()["usage_terms"] is None
    terms = {"scope": "publisher_form", "source_url": "https://example.test/terms"}
    assert post(ADMIN, clinician, reference | {"usage_terms": terms}).status_code == 403
    invalid_terms = terms | {"source_url": "http://example.test/terms"}
    assert post(ADMIN, admin, reference | {"usage_terms": invalid_terms}).status_code == 422
    assert post(ADMIN, admin, reference | {"usage_terms": terms}).status_code == 201
    assert registered()["usage_terms"] == terms
    invalid = evidence | {"source_url": "https://someone:invalid@example.test/evidence"}
    assert post(ADMIN, admin, reference | {"evidence": invalid}).status_code == 422
    invalid = evidence | {"source_url": "http://example.test/evidence"}
    assert post(ADMIN, admin, reference | {"evidence": invalid}).status_code == 422
    assert post(ADMIN, admin, reference | {"evidence": evidence}).status_code == 201
    assert get(ADMIN, clinician).status_code == 403
    assert registered()["evidence"] == evidence
    assert registered()["source_url"] == reference["source_url"]
    assert post(ADMIN, admin, reference).status_code == 201
    assert registered()["evidence"] == evidence
    assert registered()["usage_terms"] == terms
    assert post(ADMIN, admin, reference | {"usage_terms": None}).status_code == 201
    assert registered()["usage_terms"] is None
    assert registered()["evidence"] == evidence
    assert post(ADMIN, admin, reference | {"evidence": None}).status_code == 201
    assert registered()["evidence"] is None
