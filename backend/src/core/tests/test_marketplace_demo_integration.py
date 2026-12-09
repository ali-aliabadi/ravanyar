from collections.abc import Callable

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.models import Account, CatalogOrderSandboxPayment, CatalogProduct, Role
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_marketplace_sandbox_integration import DRAFTS, PAYMENTS, PRICE, draft_for

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


@override_settings(PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="")
def test_create_and_deliver_a_synthetic_order(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    buyer_phone, other_phone, admin_phone = (make_phone(number) for number in (986, 987, 988))
    buyer, other, admin = (sign_in(phone) for phone in (buyer_phone, other_phone, admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    product = CatalogProduct.objects.create(
        title="کتاب نمونهٔ آزمایشی", kind="book", price_rial=PRICE, published_at=timezone.now()
    )
    draft = draft_for(buyer, product)
    other_draft = draft_for(other, product)
    draft_path = f"{DRAFTS}/{draft}"
    action = f"{draft_path}/test-order"
    amount = {"expected_amount": 2 * PRICE}

    def provider(*args: object, **kwargs: object) -> None:
        pytest.fail("Synthetic orders must not contact the gateway")

    monkeypatch.setattr(zarinpal, "request_payment", provider)
    monkeypatch.setattr(zarinpal, "verify_payment", provider)
    with override_settings(TEST_PHONES=frozenset({buyer_phone})):
        assert get(draft_path, buyer).json()["demo_can_create"] is True
        assert post(action, other, amount).status_code == 409
        assert post(f"{DRAFTS}/{other_draft}/test-order", other, amount).status_code == 409
        with override_settings(PRELAUNCH=False):
            assert post(action, buyer, amount).status_code == 409
        with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID="test"):
            assert post(action, buyer, amount).status_code == 409
        assert post(action, buyer, {"expected_amount": PRICE}).status_code == 409
        CatalogProduct.objects.filter(pk=product.pk).update(published_at=None)
        assert post(action, buyer, amount).status_code == 409
        CatalogProduct.objects.filter(pk=product.pk).update(published_at=product.published_at)
        checkout = post(action, buyer, amount)
        assert checkout.status_code == 201 and checkout["Cache-Control"] == "no-store"
        identity = checkout.json()["id"]
        assert post(action, buyer, amount).json()["id"] == identity
        assert "demo_can_create" not in get(draft_path, buyer).json()
    row = CatalogOrderSandboxPayment.objects.get(pk=identity)
    assert row.demo and row.authority_ct is None and row.reference_ct is None
    receipt = f"{PAYMENTS}/{identity}"
    assert get(receipt, other).status_code == 404
    assert get(receipt, buyer).json()["demo"] is True
    assert get(receipt, buyer).json()["reference"] is None
    assert post(f"{draft_path}/sandbox", buyer).status_code == 409
    queue = "/api/admin/marketplace-delivery"
    assert get(queue, buyer).status_code == 403
    (item,) = get(queue, admin).json()["items"]
    assert item["id"] == identity and item["demo"] is True
    app = Client()
    for stage in ("dispatched", "delivered"):
        assert (
            app.put(
                f"{queue}/{identity}", {"stage": stage}, "application/json", **bearer(admin)
            ).status_code
            == 204
        )
    assert get(receipt, buyer).json()["delivered_at"]
