from collections.abc import Callable
from dataclasses import replace

import pytest
from django.test import Client

from core import resources
from core.crypto import blind_index
from core.models import Account, ResourceEditorialReview
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
REVIEWS = "/api/admin/resource-reviews"
RESOURCE = "sleep-guide"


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
