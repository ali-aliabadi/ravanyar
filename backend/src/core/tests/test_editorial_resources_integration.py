import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core import resources
from core.crypto import blind_index
from core.models import Account, ResourceEditorialReview
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
REVIEWS = "/api/admin/resource-reviews"
RESOURCE = "sleep-guide"


def test_legacy_stamp_survives_only_unchanged_catalog_metadata(sign_in: Callable[..., str]) -> None:
    client = sign_in(make_phone(781))
    guide = resources.ResourceId.STRESS_GUIDE_FA
    for identity in (RESOURCE, guide):
        old = asdict(resources.CATALOG[identity])
        for field in ("original_author", "author_credit_url", "editorial_reviewed_at"):
            old.pop(field)
        if identity == guide:
            old["url"] = "https://who.canto.global/b/Q3UT3"
        fingerprint = hashlib.sha256(
            json.dumps(old, ensure_ascii=False, sort_keys=True, default=str).encode()
        ).hexdigest()
        ResourceEditorialReview.objects.create(
            resource_id=identity, catalog_fingerprint=fingerprint, reviewed_at=timezone.now()
        )
    listed = {row["id"]: row for row in get("/api/resources", client).json()}
    assert listed[RESOURCE]["editorial_reviewed_at"] is not None
    assert listed[guide]["editorial_reviewed_at"] is None


def test_explore_editorial_review_is_bound_to_catalog_version(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = sign_in(make_phone(732))
    Account.objects.filter(phone_index=blind_index(make_phone(732))).update(role="admin")
    client = sign_in(make_phone(733))
    app = Client()

    def listed() -> dict[str, object]:
        return next(item for item in get("/api/resources", client).json() if item["id"] == RESOURCE)

    assert listed()["editorial_reviewed_at"] is None
    assert get(REVIEWS, client).status_code == 403
    row = next(item for item in get(REVIEWS, admin).json() if item["resource"]["id"] == RESOURCE)
    payload = {"catalog_fingerprint": row["catalog_fingerprint"]}
    path = f"{REVIEWS}/{RESOURCE}"
    assert app.put(path, payload, "application/json", **bearer(client)).status_code == 403
    assert app.put(path, payload, "application/json", **bearer(admin)).status_code == 204
    assert listed()["editorial_reviewed_at"] is not None
    assert "reviewed_by" not in listed() and "catalog_fingerprint" not in listed()
    monkeypatch.setitem(
        resources.CATALOG, RESOURCE, replace(resources.CATALOG[RESOURCE], title="عنوان تازه")
    )
    assert listed()["editorial_reviewed_at"] is None
    assert app.put(path, payload, "application/json", **bearer(admin)).status_code == 409
    updated = next(
        item for item in get(REVIEWS, admin).json() if item["resource"]["id"] == RESOURCE
    )
    fresh = {"catalog_fingerprint": updated["catalog_fingerprint"]}
    assert app.put(path, fresh, "application/json", **bearer(admin)).status_code == 204
    assert app.delete(path, **bearer(admin)).status_code == 204
    assert listed()["editorial_reviewed_at"] is None
    assert app.put(path, fresh, "application/json", **bearer(admin)).status_code == 204
    assert app.delete("/api/me", **bearer(admin)).status_code == 204
    assert ResourceEditorialReview.objects.get(pk=RESOURCE).reviewed_by_id is None


def test_withdrawal_hides_existing_exercise_links_until_reviewed_restoration(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = sign_in(make_phone(832))
    Account.objects.filter(phone_index=blind_index(make_phone(832))).update(role="admin")
    therapist, client, booking_id = session(sign_in, 833, timedelta(hours=-2))
    exercise_path = f"/api/therapist/exercises/{booking_id}"
    editor_path = f"{REVIEWS}/{RESOURCE}"
    assigned_resources = "/api/me/exercises/resources"
    app = Client()

    def editorial() -> dict[str, object]:
        return next(
            item for item in get(REVIEWS, admin).json() if item["resource"]["id"] == RESOURCE
        )

    def catalog_ids() -> list[str]:
        return [item["id"] for item in get("/api/resources", client).json()]

    draft = {"resource_id": RESOURCE, "text": "تمرین ساختگی"}
    assert post(exercise_path, therapist, {"text": "تمرین متنی دیگر"}).status_code == 201
    created = post(exercise_path, therapist, draft)
    assert created.status_code == 201
    entry = created.json()["id"]
    response = get(assigned_resources, client)
    assert response["Cache-Control"] == "no-store"
    assert response.json()["count"] == 1
    (assigned,) = response.json()["items"]
    assert set(assigned) == {"id", "resource", "complete"}
    assert assigned["id"] == entry and assigned["complete"] is False
    assert assigned["resource"]["id"] == RESOURCE
    assert get(assigned_resources, admin).status_code == 403
    other = sign_in(make_phone(835))
    assert get(assigned_resources, other).json() == {"items": [], "count": 0}
    assert (
        app.put(
            f"/api/me/exercises/{entry}", {"complete": True}, "application/json", **bearer(client)
        ).status_code
        == 204
    )
    review = {"catalog_fingerprint": editorial()["catalog_fingerprint"]}
    assert get(assigned_resources, client).json()["items"][0]["complete"] is True
    assert post(f"{editor_path}/withdraw", client).status_code == 403
    assert post(f"{editor_path}/restore", client, review).status_code == 403
    assert post(f"{editor_path}/withdraw", admin).status_code == 204
    assert RESOURCE not in catalog_ids()
    assert get(assigned_resources, client).json() == {"items": [], "count": 0}
    assert editorial()["withdrawn_at"] is not None
    assert app.delete(editor_path, **bearer(admin)).status_code == 204
    assert app.put(editor_path, review, "application/json", **bearer(admin)).status_code == 409
    assert post(exercise_path, therapist, draft).status_code == 409
    item = get("/api/me/exercises", client).json()["items"][0]
    assert item["text"] == draft["text"] and item["complete"] is True and item["resource"] is None
    assert get(exercise_path, therapist).json()["items"][0]["resource"] is None

    monkeypatch.setitem(
        resources.CATALOG, RESOURCE, replace(resources.CATALOG[RESOURCE], title="عنوان بازبینی‌شده")
    )
    assert post(f"{editor_path}/restore", admin, review).status_code == 409
    assert RESOURCE not in catalog_ids()
    current = {"catalog_fingerprint": editorial()["catalog_fingerprint"]}
    assert post(f"{editor_path}/restore", admin, current).status_code == 204
    assert RESOURCE in catalog_ids()
    restored = get("/api/me/exercises", client).json()["items"][0]
    assert restored["resource"]["id"] == RESOURCE
    assert restored["complete"] is True
    assert get(assigned_resources, client).json()["items"][0]["resource"]["id"] == RESOURCE
