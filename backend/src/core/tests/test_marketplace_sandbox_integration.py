from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.errors import PaymentUnavailableError
from core.models import Account, CatalogOrderDraft, CatalogOrderSandboxPayment, CatalogProduct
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
def test_verified_buyer_can_repeat_a_purchase_without_reusing_its_receipt(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    buyer, other = (sign_in(make_phone(number)) for number in (984, 985))
    item = CatalogProduct.objects.create(
        title="کتاب ساختگی", kind="book", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(buyer, item)
    path = f"{DRAFTS}/{draft}"
    repeat = f"{path}/repeat"
    authorities: list[str] = []

    def request_payment(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert amount == 2 * PRICE and mode == zarinpal.Mode.SANDBOX
        authority = f"S{len(authorities) + 1:035d}"
        authorities.append(authority)
        return authority

    monkeypatch.setattr(zarinpal, "request_payment", request_payment)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda _, authority, **_kwargs: authority[-6:])
    assert post(repeat, other).status_code == 404
    assert post(repeat, buyer).status_code == 409
    original = post(f"{path}/sandbox", buyer).json()["id"]
    assert post(f"{PAYMENTS}/{original}/verify", buyer).json()["status"] == "verified"
    assert get(path, buyer).json()["can_repeat"] is True
    CatalogProduct.objects.filter(pk=item.pk).update(price_rial=2 * PRICE)
    assert post(repeat, buyer).status_code == 409
    CatalogProduct.objects.filter(pk=item.pk).update(price_rial=PRICE)
    response = post(repeat, buyer)
    assert response.status_code == 201 and response["Cache-Control"] == "no-store"
    successor = response.json()["id"]
    assert successor != str(draft) and len(authorities) == 1
    assert post(repeat, buyer).json()["id"] == successor
    assert draft_for(buyer, item) == draft
    new_path = f"{DRAFTS}/{successor}"
    assert get(new_path, other).status_code == 404
    new_draft = get(new_path, buyer).json()
    assert new_draft["items"] == get(path, buyer).json()["items"]
    assert new_draft["sandbox_payment_id"] is None
    payment = post(f"{new_path}/sandbox", buyer).json()["id"]
    assert payment != original and len(authorities) == 2
    assert post(f"{PAYMENTS}/{payment}/verify", buyer).json()["status"] == "verified"
    assert get(f"{PAYMENTS}/{original}", buyer).json()["reference"] == "000001"
    assert post(f"{new_path}/repeat", buyer).json()["id"] != successor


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

    def authorize(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        calls.append((amount, callback))
        return AUTHORITY

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str | None:
        assert mode == zarinpal.Mode.SANDBOX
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
def test_marketplace_delivery_is_scoped_and_preserves_progress(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    buyer, other = (sign_in(make_phone(phone)) for phone in (978, 979))
    admin_phone = make_phone(980)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    product = CatalogProduct.objects.create(
        title="کتاب ساختگی", kind="book", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(buyer, product)
    monkeypatch.setattr(zarinpal, "request_payment", lambda *_, **_kwargs: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *_, **_kwargs: REFERENCE)
    identity = post(f"{DRAFTS}/{draft}/sandbox", buyer).json()["id"]
    receipt = f"{PAYMENTS}/{identity}"
    queue = "/api/admin/marketplace-delivery"
    action = f"{queue}/{identity}"
    app = Client()

    def advance(actor: str, stage: str) -> int:
        return app.put(action, {"stage": stage}, "application/json", **bearer(actor)).status_code

    assert get(queue, buyer).status_code == 403
    assert get(queue, admin).json()["items"] == []
    assert advance(admin, "dispatched") == 404
    assert post(f"{receipt}/verify", buyer).json()["status"] == "verified"
    assert post(f"{receipt}/cancel-test-order", buyer).status_code == 404
    listing = get(queue, admin)
    assert listing["Cache-Control"] == "no-store"
    (item,) = listing.json()["items"]
    assert set(item) == {"id", "verified_at", "dispatched_at", "delivered_at"}
    assert item["id"] == identity and item["dispatched_at"] is None
    assert get(f"{queue}?status=unknown", admin).status_code == 422
    assert get(f"{queue}?status=awaiting", admin).json()["items"] == [item]
    assert get(f"{queue}?status=dispatched", admin).json()["items"] == []
    assert advance(other, "dispatched") == 403
    assert advance(admin, "delivered") == 409
    assert advance(admin, "dispatched") == 204
    dispatched = get(receipt, buyer).json()
    assert get(f"{queue}?status=awaiting", admin).json()["items"] == []
    assert get(f"{queue}?status=dispatched", admin).json()["items"][0]["id"] == identity
    assert dispatched["dispatched_at"] and "delivered_at" not in dispatched
    assert advance(admin, "dispatched") == 204
    assert advance(admin, "delivered") == 204
    delivered = get(receipt, buyer).json()
    assert delivered["dispatched_at"] == dispatched["dispatched_at"]
    assert delivered["delivered_at"] >= dispatched["dispatched_at"]
    assert get(f"{queue}?status=dispatched", admin).json()["items"] == []
    assert get(f"{queue}?status=delivered", admin).json()["items"][0]["id"] == identity
    assert delivered["status"] == "verified" and delivered["reference"] == REFERENCE
    assert advance(admin, "dispatched") == advance(admin, "delivered") == 204
    assert get(receipt, buyer).json() == delivered
    assert get(receipt, other).status_code == 404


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

    def unavailable(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        raise PaymentUnavailableError

    monkeypatch.setattr(zarinpal, "request_payment", unavailable)
    assert post(start, buyer).status_code == 503
    row = CatalogOrderSandboxPayment.objects.get(draft_id=draft)
    assert row.status == "failed" and row.authority_ct is None
    monkeypatch.setattr(zarinpal, "request_payment", lambda *_, **_kwargs: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *_, **_kwargs: REFERENCE)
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


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=CALLBACK
)
def test_marketplace_payment_review_is_metadata_only_and_retriable(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    buyer = sign_in(make_phone(975))
    admin_phone = make_phone(976)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    product = CatalogProduct.objects.create(
        title="کتاب ساختگی", kind="book", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(buyer, product)
    monkeypatch.setattr(zarinpal, "request_payment", lambda *_, **_kwargs: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *_, **_kwargs: REFERENCE)
    identity = post(f"{DRAFTS}/{draft}/sandbox", buyer).json()["id"]
    path = f"{PAYMENTS}/{identity}"
    queue = "/api/admin/marketplace-payment-reviews"
    assert get(queue, buyer).status_code == 403
    assert get(queue, admin).json()["items"] == []
    assert post(f"{queue}/{identity}", admin).status_code == 404
    CatalogProduct.objects.filter(pk=product.pk).update(published_at=None)
    receipt = post(f"{path}/verify", buyer).json()
    assert receipt["status"] == "review" and receipt["reviewed_at"] is None
    assert get(path, admin).status_code == 403
    response = get(queue, admin)
    assert response["Cache-Control"] == "no-store"
    (review,) = response.json()["items"]
    assert set(review) == {"id", "verified_at"} and review["id"] == identity
    assert get(f"{queue}/{identity}/reference", admin).status_code == 404
    assert post(f"{queue}/{identity}", buyer).status_code == 403
    assert post(f"{queue}/{identity}", admin).status_code == 204
    after = get(path, buyer).json()
    assert after["status"] == "review" and after["reviewed_at"]
    assert after == receipt | {"reviewed_at": after["reviewed_at"]}
    assert post(f"{queue}/{identity}", admin).status_code == 204
    assert get(path, buyer).json() == after
    assert get(queue, admin).json()["items"] == []
