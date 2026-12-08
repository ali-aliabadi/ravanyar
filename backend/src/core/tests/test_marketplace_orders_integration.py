from collections.abc import Callable

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import AccessLog, Account, CatalogOrderDraft, CatalogProduct, Purpose
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
CART = "/api/me/marketplace-cart"
ORDERS = "/api/me/marketplace-orders"
JSON = "application/json"


def test_order_draft_requires_current_quote_and_keeps_encrypted_private_snapshot(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(969)
    buyer = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(970)))
    therapist = bearer(sign_in(make_phone(971), role="therapist"))
    account = Account.objects.get(phone_index=blind_index(phone))
    item = CatalogProduct.objects.create(
        title="کتاب آموزشی ساختگی",
        kind="book",
        price_rial=20000,
        published_at=timezone.now(),
    )
    app = Client()
    cart_item = f"{CART}/{item.pk}"
    assert app.get(ORDERS).status_code == 401
    assert app.get(ORDERS, **therapist).status_code == 403
    assert app.put(cart_item, {"quantity": 2}, JSON, **buyer).status_code == 204
    revision = app.get(f"{CART}/quote", **buyer).json()["revision"]
    assert app.post(ORDERS, {"revision": revision}, JSON, **other).status_code == 409
    CatalogProduct.objects.filter(pk=item.pk).update(price_rial=25000)
    assert app.post(ORDERS, {"revision": revision}, JSON, **buyer).status_code == 409
    current = app.get(f"{CART}/quote", **buyer).json()
    payload = {"revision": current["revision"]}
    draft = app.post(ORDERS, payload, JSON, **buyer)
    assert draft.status_code == 201 and draft["Cache-Control"] == "no-store"
    identity = draft.json()["id"]
    path = f"{ORDERS}/{identity}"
    assert app.post(ORDERS, payload, JSON, **buyer).json()["id"] == identity
    assert CatalogOrderDraft.objects.count() == 1
    stored = CatalogOrderDraft.objects.get(pk=identity)
    assert item.title.encode() not in bytes(stored.snapshot_ct)
    assert str(item.pk).encode() not in bytes(stored.snapshot_ct)
    assert app.get(ORDERS, **other).json()["count"] == 0
    assert app.get(path, **other).status_code == 404
    assert app.delete(path, **other).status_code == 404
    summary = app.get(ORDERS, **buyer)
    assert summary["Cache-Control"] == "no-store"
    assert set(summary.json()["items"][0]) == {"id", "created_at"}

    CatalogProduct.objects.filter(pk=item.pk).update(price_rial=15000, title="عنوان تازه")
    assert app.post(ORDERS, payload, JSON, **buyer).json()["id"] == identity
    response = app.get(path, **buyer)
    assert response["Cache-Control"] == "no-store"
    assert response.json()["items"] == current["items"]
    assert response.json()["subtotal_rial"] == 50000
    assert app.get(CART, **buyer).json()[0]["quantity"] == 2
    assert AccessLog.objects.filter(
        actor=account, subject=account, purpose=Purpose.MARKETPLACE_ORDER
    )
    assert app.delete(path, **buyer).status_code == 204
    assert app.get(path, **buyer).status_code == 404
    latest = app.get(f"{CART}/quote", **buyer).json()["revision"]
    assert app.post(ORDERS, {"revision": latest}, JSON, **buyer).status_code == 201
    assert app.delete("/api/me", **buyer).status_code == 204
    assert not CatalogOrderDraft.objects.filter(client=account).exists()
