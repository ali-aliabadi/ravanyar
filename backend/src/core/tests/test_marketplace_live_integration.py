from collections.abc import Callable

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.models import (
    AccessLog,
    Account,
    CatalogOrderSandboxPayment,
    CatalogProduct,
    Purpose,
    Role,
)
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_marketplace_sandbox_integration import DRAFTS, PAYMENTS, PRICE, draft_for

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
MERCHANT = "00000000-0000-4000-8000-000000000210"
CALLBACK = "https://ravanyar.example/api/payments/zarinpal/return"
AUTHORITY = "A" + "v" * 35
REFERENCE = "421042"


@override_settings(
    PRELAUNCH=False,
    ZARINPAL_LIVE_MARKETPLACE_CHECKOUT=True,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=CALLBACK,
)
@pytest.mark.parametrize("stale", [False, True])
def test_live_marketplace_pins_the_buyer_amount_and_merchant(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch, stale: bool
) -> None:
    customer, other = (sign_in(make_phone(number)) for number in (981, 982))
    admin_phone = make_phone(983)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    product = CatalogProduct.objects.create(
        title="کتاب ساختگی", kind="book", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(customer, product)
    draft_path = f"{DRAFTS}/{draft}"
    start = f"{draft_path}/checkout"
    amount = {"expected_amount": 2 * PRICE}
    requests: list[tuple[int, str]] = []
    verifies: list[tuple[int, str]] = []

    def request_payment(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.LIVE
        requests.append((amount, callback))
        return AUTHORITY

    def verify_payment(amount: int, authority: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.LIVE
        verifies.append((amount, authority))
        return REFERENCE

    monkeypatch.setattr(zarinpal, "request_payment", request_payment)
    monkeypatch.setattr(zarinpal, "verify_payment", verify_payment)
    with override_settings(PRELAUNCH=True):
        assert "live_can_start" not in get(draft_path, customer).json()
        assert post(start, customer, amount).status_code == 409
    with override_settings(ZARINPAL_LIVE_MARKETPLACE_CHECKOUT=False):
        assert post(start, customer, amount).status_code == 409
    assert post(f"{draft_path}/sandbox", customer).status_code == 409
    assert post(start, other, amount).status_code == 404
    assert post(start, customer, {"expected_amount": PRICE}).status_code == 409
    assert requests == []
    assert get(draft_path, customer).json()["live_can_start"] is True

    begun = post(start, customer, amount)
    assert begun.status_code == 201 and begun["Cache-Control"] == "no-store"
    intent = begun.json()
    identity = intent["id"]
    assert intent["payment_url"] == zarinpal.payment_url(AUTHORITY, mode=zarinpal.Mode.LIVE)
    assert requests == [(2 * PRICE, f"{CALLBACK}?marketplace_checkout={identity}")]
    assert post(start, customer, amount).json() == intent
    assert len(requests) == 1
    detail = get(draft_path, customer).json()
    assert detail["sandbox_payment_id"] is None and detail["live_payment_id"] == identity
    assert get(f"{PAYMENTS}/{identity}", customer).status_code == 404

    path = f"/api/me/marketplace-payments/{identity}"
    assert get(path, other).status_code == 404
    assert post(f"{path}/verify", other).status_code == 404
    callback = Client().get(
        f"/api/payments/zarinpal/return?marketplace_checkout={identity}&status=OK"
    )
    assert callback.status_code == 303
    assert callback["Location"] == f"/#marketplace/orders/live-payment/{identity}/return"
    assert callback["Cache-Control"] == "no-store" and callback["Referrer-Policy"] == "no-referrer"
    assert verifies == []
    with override_settings(ZARINPAL_LIVE_MERCHANT_ID="changed"):
        assert post(start, customer, amount).status_code == 409
        assert post(f"{path}/verify", customer).status_code == 409
    if stale:
        CatalogProduct.objects.filter(pk=product.pk).update(published_at=None)
    with override_settings(ZARINPAL_LIVE_MARKETPLACE_CHECKOUT=False):
        receipt = post(f"{path}/verify", customer)
    assert receipt.status_code == 200
    assert receipt.json()["status"] == ("review" if stale else "verified")
    assert receipt.json()["reference"] == REFERENCE
    assert post(f"{path}/verify", customer).json() == receipt.json()
    assert verifies == [(2 * PRICE, AUTHORITY)]
    assert get("/api/admin/marketplace-delivery", admin).json()["items"] == []
    assert post(start, customer, amount).status_code == 409
    row = CatalogOrderSandboxPayment.objects.get(pk=identity)
    assert row.gateway_mode == zarinpal.Mode.LIVE
    assert row.gateway_account_index == zarinpal.account_fingerprint(zarinpal.Mode.LIVE)
    assert row.reference_ct is not None and REFERENCE.encode() not in bytes(row.reference_ct)

    queue = "/api/admin/marketplace-payment-reviews"
    details = f"{queue}/{identity}/reference"
    assert get(details, customer).status_code == 403
    assert get(details, other).status_code == 403
    if not stale:
        assert get(details, admin).status_code == 404
        assert get(queue, admin).json()["items"] == []
        return
    (case,) = get(queue, admin).json()["items"]
    assert set(case) == {"id", "verified_at", "gateway_mode", "can_reconcile"}
    assert case["gateway_mode"] == "live" and case["can_reconcile"] is True
    reference = get(details, admin)
    assert reference["Cache-Control"] == "no-store"
    assert reference.json() == {
        "id": identity,
        "amount": 2 * PRICE,
        "verified_at": case["verified_at"],
        "reference": REFERENCE,
    }
    actor = Account.objects.get(phone_index=blind_index(admin_phone))
    assert (
        AccessLog.objects.filter(
            actor=actor, purpose=Purpose.MARKETPLACE_PAYMENT_RECONCILE, decision="allowed"
        ).count()
        == 1
    )
    assert post(f"{queue}/{identity}", admin).status_code == 204
    row.refresh_from_db()
    reviewed_at = row.reviewed_at
    assert row.reviewed_by == actor and reviewed_at is not None
    assert post(f"{queue}/{identity}", admin).status_code == 204
    row.refresh_from_db()
    assert row.reviewed_at == reviewed_at
    assert get(queue, admin).json()["items"] == []
    assert get(details, admin).status_code == 404
    assert get(path, customer).json()["reference"] == REFERENCE
