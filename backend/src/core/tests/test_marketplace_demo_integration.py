from collections.abc import Callable

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.models import Account, CatalogOrderSandboxPayment, CatalogProduct, CatalogSeller, Role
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
    with override_settings(TEST_PHONES=frozenset({buyer_phone})):
        assert post(f"{receipt}/cancel-test-order", buyer).status_code == 409


@override_settings(PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="")
def test_only_the_buyer_can_cancel_an_undispatched_test_order(
    sign_in: Callable[..., str],
) -> None:
    owner_phone, other_phone, admin_phone = (make_phone(number) for number in (1850, 1851, 1852))
    owner, other, admin = (sign_in(phone) for phone in (owner_phone, other_phone, admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    seller = CatalogSeller.objects.create(
        name="Synthetic publisher", kind="publisher", description="Synthetic seller profile"
    )
    replacement = CatalogSeller.objects.create(
        name="Second publisher", kind="publisher", description="Synthetic replacement profile"
    )
    unit_price = PRICE + 25
    product = CatalogProduct.objects.create(
        title="Synthetic book",
        kind="book",
        price_rial=unit_price,
        published_at=timezone.now(),
        seller_profile=seller,
    )
    draft = draft_for(owner, product)
    create = f"{DRAFTS}/{draft}/test-order"
    total = 2 * unit_price
    amount = {"expected_amount": total}
    queue = "/api/admin/marketplace-delivery"
    with override_settings(TEST_PHONES=frozenset({owner_phone, other_phone})):
        identity = post(create, owner, amount).json()["id"]
        seller.refresh_from_db()
        assert (seller.demo_order_count, seller.demo_order_total_rial) == (1, total)
        assert post(create, owner, amount).json()["id"] == identity
        sales = {
            item["id"]: item["demo_activity"]
            for item in get("/api/admin/marketplace/sellers", admin).json()["items"]
        }
        assert sales[str(seller.pk)] == {"order_count": 1, "subtotal_rial": total}
        commission = f"/api/admin/marketplace/sellers/{seller.pk}/demo-commission"
        preview = f"{commission}?basis_points=100"
        expected_cut = (total + 50) // 100
        assert get(preview, admin).json() == {
            "subtotal_rial": str(total),
            "platform_rial": str(expected_cut),
            "seller_rial": str(total - expected_cut),
        }
        assert get(f"{commission}?basis_points=0", admin).json()["platform_rial"] == "0"
        assert get(f"{commission}?basis_points=10000", admin).json()["seller_rial"] == "0"
        assert get(f"{commission}?basis_points=10001", admin).status_code == 422
        assert get(preview, owner).status_code == 403
        assert get("/api/admin/marketplace/sellers", other).status_code == 403
        with override_settings(PRELAUNCH=False):
            outside_staging = get("/api/admin/marketplace/sellers", admin).json()["items"]
            assert all("demo_activity" not in item for item in outside_staging)
            assert get(preview, admin).status_code == 404
        order = CatalogOrderSandboxPayment.objects.get(pk=identity)
        assert order.demo_seller_totals_ct is not None
        assert str(seller.pk).encode() not in order.demo_seller_totals_ct
        path = f"{PAYMENTS}/{identity}"
        cancel = f"{path}/cancel-test-order"
        assert get(path, owner).json()["demo_can_cancel"] is True
        assert post(cancel, other).status_code == 404
        assert post(cancel, admin).status_code == 403
        assert [item["id"] for item in get(queue, admin).json()["items"]] == [identity]
        CatalogProduct.objects.filter(pk=product.pk).update(seller_profile=replacement)
        assert post(cancel, owner).status_code == 204
        receipt = get(path, owner).json()
        assert receipt["cancelled_at"] and receipt["status"] == "verified"
        assert receipt["reference"] is None and "demo_can_cancel" not in receipt
        assert post(cancel, owner).status_code == 204
        seller.refresh_from_db()
        replacement.refresh_from_db()
        assert (seller.demo_order_count, seller.demo_order_total_rial) == (0, 0)
        assert (replacement.demo_order_count, replacement.demo_order_total_rial) == (0, 0)
        assert post(create, owner, amount).json()["id"] == identity
        assert get(path, owner).json() == receipt
        assert get(queue, admin).json()["items"] == []
        history = f"{queue}?status=cancelled"
        assert get(history, owner).status_code == 403
        (cancelled,) = get(history, admin).json()["items"]
        assert cancelled["id"] == identity and cancelled["cancelled_at"] == receipt["cancelled_at"]
        assert cancelled["dispatched_at"] is None
        assert (
            Client()
            .put(
                f"{queue}/{identity}", {"stage": "dispatched"}, "application/json", **bearer(admin)
            )
            .status_code
            == 404
        )
