from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.errors import PaymentUnavailableError
from core.models import CatalogOrderDraft, CatalogOrderSandboxPayment, CatalogProduct
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
CART = "/api/me/marketplace-cart"
DRAFTS = "/api/me/marketplace-orders"
PAYMENTS = "/api/me/marketplace-sandbox-payments"
CALLBACK = "https://ravanyar.example/"
PRICE = 10000
AUTHORITY = "S" + 35 * "q"
REFERENCE = "135790"


def draft_for(token: str, item: CatalogProduct, count: int = 2) -> UUID:
    assert (
        Client()
        .put(f"{CART}/{item.pk}", {"quantity": count}, "application/json", **bearer(token))
        .status_code
        == 204
    )
    revision = get(f"{CART}/quote", token).json()["revision"]
    return UUID(post(DRAFTS, token, {"revision": revision}).json()["id"])


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=CALLBACK
)
def test_marketplace_sandbox_checks_current_offer_and_stores_private_verified_receipt(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    buyer, other = (sign_in(make_phone(phone)) for phone in (972, 973))
    product = CatalogProduct.objects.create(
        title="کتاب ساختگی", kind="book", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(buyer, product)
    start = f"{DRAFTS}/{draft}/sandbox"
    calls: list[tuple[int, str]] = []
    verifies: list[tuple[int, str]] = []

    def authorize(amount: int, callback: str) -> str:
        calls.append((amount, callback))
        return AUTHORITY

    def verify(amount: int, authority: str) -> str | None:
        verifies.append((amount, authority))
        return REFERENCE if len(verifies) > 1 else None

    monkeypatch.setattr(zarinpal, "request_payment", authorize)
    monkeypatch.setattr(zarinpal, "verify_payment", verify)
    with override_settings(PRELAUNCH=False):
        assert post(start, buyer).status_code == 409
    assert post(start, other).status_code == 404
    CatalogProduct.objects.filter(pk=product.pk).update(title="عنوان تازه")
    assert post(start, buyer).status_code == 409
    assert calls == []
    CatalogProduct.objects.filter(pk=product.pk).update(title=product.title)
    begun = post(start, buyer)
    assert begun.status_code == 201 and begun["Cache-Control"] == "no-store"
    intent = begun.json()
    identity = intent["id"]
    assert calls == [(2 * PRICE, f"{CALLBACK}?marketplace_checkout={identity}")]
    assert intent["payment_url"] == zarinpal.payment_url(AUTHORITY)
    assert post(start, buyer).json() == intent
    assert len(calls) == 1
    assert Client().delete(f"{DRAFTS}/{draft}", **bearer(buyer)).status_code == 409
    assert get(f"{DRAFTS}/{draft}", buyer).json()["sandbox_payment_id"] == identity

    path = f"{PAYMENTS}/{identity}"
    assert get(path, other).status_code == 404
    assert post(f"{path}/verify", other).status_code == 404
    assert get(f"{path}?Status=OK&Authority=fixture", buyer).json()["status"] == "pending"
    assert verifies == []
    assert post(f"{path}/verify", buyer).json()["status"] == "pending"
    receipt = post(f"{path}/verify", buyer)
    assert receipt["Cache-Control"] == "no-store"
    assert receipt.json()["status"] == "verified" and receipt.json()["reference"] == REFERENCE
    assert post(f"{path}/verify", buyer).json() == receipt.json()
    assert verifies == [(2 * PRICE, AUTHORITY)] * 2
    assert post(start, buyer).status_code == 409
    row = CatalogOrderSandboxPayment.objects.get(pk=identity)
    assert row.authority_ct and AUTHORITY.encode() not in bytes(row.authority_ct)
    assert row.reference_ct and REFERENCE.encode() not in bytes(row.reference_ct)
    assert Client().delete("/api/me", **bearer(buyer)).status_code == 204
    assert not CatalogOrderSandboxPayment.objects.exists()
    assert not CatalogOrderDraft.objects.exists()


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=CALLBACK
)
@pytest.mark.parametrize("late", [True, False])
def test_marketplace_sandbox_retries_failed_issuance_and_reviews_invalid_offer(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch, late: bool
) -> None:
    buyer = sign_in(make_phone(974))
    product = CatalogProduct.objects.create(
        title="محصول نمونه", kind="tool", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(buyer, product)
    start = f"{DRAFTS}/{draft}/sandbox"

    def unavailable(amount: int, callback: str) -> str:
        raise PaymentUnavailableError

    monkeypatch.setattr(zarinpal, "request_payment", unavailable)
    assert post(start, buyer).status_code == 503
    row = CatalogOrderSandboxPayment.objects.get(draft_id=draft)
    assert row.status == "failed" and row.authority_ct is None
    monkeypatch.setattr(zarinpal, "request_payment", lambda *_: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *_: REFERENCE)
    assert post(start, buyer).json()["id"] == str(row.pk)
    if late:
        CatalogOrderSandboxPayment.objects.filter(pk=row.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
    else:
        CatalogProduct.objects.filter(pk=product.pk).update(published_at=None)
    assert post(start, buyer).status_code == 409
    response = post(f"{PAYMENTS}/{row.pk}/verify", buyer)
    assert response.json()["status"] == "review"
    assert response.json()["reference"] == REFERENCE
