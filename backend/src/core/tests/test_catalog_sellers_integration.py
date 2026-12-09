from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

PUBLIC = "/api/marketplace/sellers"
EDITOR = "/api/admin/marketplace/sellers"
JSON = "application/json"


def test_marketplace_seller_publications_require_administration(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(963)
    admin = bearer(sign_in(phone))
    visitor = bearer(sign_in(make_phone(964)))
    Account.objects.filter(phone_index=blind_index(phone)).update(role="admin")
    app = Client()
    fields = {
        "name": "ناشر نمونه",
        "description": "معرفی عمومی ناشر آموزشی نمونه",
        "kind": "publisher",
    }
    assert app.get(PUBLIC).status_code == 401
    assert app.get(EDITOR, **visitor).status_code == 403
    assert app.post(EDITOR, fields, JSON, **visitor).status_code == 403
    assert app.post(EDITOR, fields | {"kind": "invalid"}, JSON, **admin).status_code == 422
    assert app.post(EDITOR, fields | {"name": " "}, JSON, **admin).status_code == 422
    draft = app.post(EDITOR, fields, JSON, **admin)
    assert draft.status_code == 201
    identity = draft.json()["id"]
    public = f"{PUBLIC}/{identity}"
    editor = f"{EDITOR}/{identity}"
    publish = f"{editor}/publish"
    initial = app.get(EDITOR, **admin)
    assert initial["Cache-Control"] == "no-store"
    assert initial.json()["items"] == [
        fields
        | {
            "id": identity,
            "published_at": None,
            "published_product_count": 0,
            "draft_product_count": 0,
            "reviewed_product_count": 0,
            "sponsored_product_count": 0,
        }
    ]
    assert app.get(public, **visitor).status_code == 404
    assert app.get(PUBLIC, **visitor).json()["items"] == []

    assert app.post(publish, **visitor).status_code == 403
    assert app.post(publish, **admin).status_code == 204
    assert app.get(public, **visitor).json() == fields | {"id": identity}
    assert app.get(f"{PUBLIC}?kind=publisher", **visitor).json()["count"] == 1
    assert app.get(f"{PUBLIC}?kind=clinic", **visitor).json()["count"] == 0
    assert app.put(editor, fields, JSON, **admin).status_code == 409
    assert app.delete(publish, **admin).status_code == 204
    assert app.get(public, **visitor).status_code == 404
    updated = fields | {"description": "متن معرفی تازه"}
    assert app.put(editor, updated, JSON, **admin).status_code == 204
    assert app.post(publish, **admin).status_code == 204
    assert app.get(public, **visitor).json() == updated | {"id": identity}


def test_seller_products_follow_independent_publication_and_review(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(965)
    admin = bearer(sign_in(phone))
    visitor = bearer(sign_in(make_phone(966)))
    Account.objects.filter(phone_index=blind_index(phone)).update(role="admin")
    app = Client()
    details = {"name": "فروشنده نمونه", "description": "معرفی عمومی نمونه", "kind": "vendor"}
    seller = app.post(EDITOR, details, JSON, **admin).json()["id"]
    seller_publish = f"{EDITOR}/{seller}/publish"
    products = "/api/admin/marketplace"
    listing = {
        "title": "کتاب آموزشی",
        "description": "توضیحات نمونهٔ محصول",
        "seller_name": "نام درج‌شده",
        "kind": "book",
        "sponsored": True,
    }
    identity = app.post(products, listing, JSON, **admin).json()["id"]
    item = f"{products}/{identity}"
    link = f"{item}/seller"
    association = {"seller_profile_id": seller}
    assert app.put(link, association, JSON, **visitor).status_code == 403
    assert app.put(link, association, JSON, **admin).status_code == 404
    assert app.post(seller_publish, **admin).status_code == 204
    (before,) = app.get(products, **admin).json()["items"]
    review = {"revision": before["quality_review_revision"], "reviewed": True}
    assert app.put(f"{item}/quality-review", review, JSON, **admin).status_code == 204
    assert app.put(link, association, JSON, **admin).status_code == 204
    (linked,) = app.get(products, **admin).json()["items"]
    assert linked["seller_profile_id"] == seller and linked["quality_reviewed_at"] is None
    assert app.put(f"{item}/quality-review", review, JSON, **admin).status_code == 409
    summary = app.get(EDITOR, **admin).json()["items"][0]
    assert summary["draft_product_count"] == 1 and summary["published_product_count"] == 0
    assert summary["reviewed_product_count"] == summary["sponsored_product_count"] == 0
    review["revision"] = linked["quality_review_revision"]
    assert app.put(f"{item}/quality-review", review, JSON, **admin).status_code == 204
    seller_catalog = f"/api/marketplace?seller={seller}"
    assert app.get(seller_catalog, **visitor).json()["count"] == 0
    assert app.post(f"{item}/publish", **admin).status_code == 204
    summary = app.get(EDITOR, **admin).json()["items"][0]
    assert summary["draft_product_count"] == 0 and summary["published_product_count"] == 1
    assert summary["reviewed_product_count"] == summary["sponsored_product_count"] == 1
    (public,) = app.get(seller_catalog, **visitor).json()["items"]
    assert public["seller_profile_id"] == seller and public["sponsored"] is True
    assert public["seller_name"] == listing["seller_name"]
    assert app.put(link, {"seller_profile_id": None}, JSON, **admin).status_code == 409
    assert app.delete(seller_publish, **admin).status_code == 204
    assert app.get(seller_catalog, **visitor).json()["count"] == 0
    (still_visible,) = app.get("/api/marketplace", **visitor).json()["items"]
    assert still_visible["seller_profile_id"] is None
    assert still_visible["seller_name"] == listing["seller_name"]
    assert app.post(seller_publish, **admin).status_code == 204
    assert app.get(seller_catalog, **visitor).json()["items"] == [public]
    assert app.delete(f"{item}/publish", **admin).status_code == 204
    service_kind = {"kind": "family", "provider_url": "https://example.test/service"}
    assert app.put(item, listing | service_kind, JSON, **admin).status_code == 204
    (service,) = app.get(products, **admin).json()["items"]
    assert service["seller_profile_id"] is None
    assert app.put(link, association, JSON, **admin).status_code == 404
    assert app.get(EDITOR, **admin).json()["items"][0]["draft_product_count"] == 0
