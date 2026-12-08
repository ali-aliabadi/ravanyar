from collections.abc import Callable

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import AccessLog, Account, CatalogProduct, Purpose
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

CART = "/api/me/marketplace-cart"
JSON = "application/json"


def test_cart_stays_private_and_resolves_current_published_prices(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(944)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(945)))
    staff = bearer(sign_in(make_phone(946), role="therapist"))
    admin_phone = make_phone(947)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    app = Client()
    listing = {
        "title": "کتاب ساختگی",
        "description": "کتاب آموزشی نمونه",
        "seller_name": "ناشر نمونه",
        "kind": "book",
        "price_rial": 40000,
    }
    created = app.post("/api/admin/marketplace", listing, JSON, **admin)
    identity = created.json()["id"]
    editor = f"/api/admin/marketplace/{identity}"
    publish = f"{editor}/publish"
    item = f"{CART}/{identity}"
    assert app.get(CART).status_code == 401
    assert app.get(CART, **staff).status_code == 403
    assert app.get(CART, **admin).status_code == 403
    assert app.put(item, {}, JSON, **staff).status_code == 403
    assert app.put(item, {}, JSON, **owner).status_code == 404

    assert app.post(publish, **admin).status_code == 204
    assert app.put(item, {"quantity": True}, JSON, **owner).status_code == 422
    assert app.put(item, {"quantity": 10}, JSON, **owner).status_code == 422
    assert app.put(item, {}, JSON, **owner).status_code == 204
    assert app.put(item, {"quantity": 3}, JSON, **owner).status_code == 204
    assert app.put(item, {}, JSON, **owner).status_code == 204
    account = Account.objects.get(phone_index=blind_index(phone))
    assert account.marketplace_cart_ct is not None
    assert identity.encode() not in bytes(account.marketplace_cart_ct)
    response = app.get(CART, **owner)
    assert response["Cache-Control"] == "no-store"
    (entry,) = response.json()
    assert entry == {"id": identity, "quantity": 3, "title": listing["title"], "price_rial": 40000}
    assert AccessLog.objects.filter(
        actor=account, subject=account, purpose=Purpose.MARKETPLACE_CART
    )
    assert app.get(CART, **other).json() == []
    assert app.delete(item, **other).status_code == 204

    assert app.delete(publish, **admin).status_code == 204
    assert app.put(item, {"quantity": 4}, JSON, **owner).status_code == 404
    assert app.get(CART, **owner).json() == [entry | {"title": None, "price_rial": None}]
    assert app.put(editor, listing | {"price_rial": 70000}, JSON, **admin).status_code == 204
    assert app.post(publish, **admin).status_code == 204
    assert app.get(CART, **owner).json() == [entry | {"price_rial": 70000}]
    assert app.delete(item, **owner).status_code == 204
    assert app.delete(item, **owner).status_code == 204
    account.refresh_from_db()
    assert account.marketplace_cart_ct is None

    assert app.put(item, {}, JSON, **owner).status_code == 204
    assert app.delete("/api/me", **owner).status_code == 204
    account.refresh_from_db()
    assert account.marketplace_cart_ct is None and account.wrapped_key is None


def test_cart_capacity_and_product_only_scope(sign_in: Callable[..., str]) -> None:
    owner = bearer(sign_in(make_phone(948)))
    app = Client()
    rows = CatalogProduct.objects.bulk_create(
        [
            CatalogProduct(title=f"Fixture {index}", kind="book", published_at=timezone.now())
            for index in range(21)
        ]
    )
    service = CatalogProduct.objects.create(
        title="Synthetic provider", kind="family", published_at=timezone.now()
    )
    assert app.put(f"{CART}/{service.pk}", {}, JSON, **owner).status_code == 404
    for product in rows[:20]:
        assert app.put(f"{CART}/{product.pk}", {}, JSON, **owner).status_code == 204
    assert app.put(f"{CART}/{rows[20].pk}", {}, JSON, **owner).status_code == 409
    assert app.put(f"{CART}/{rows[0].pk}", {"quantity": 9}, JSON, **owner).status_code == 204
    assert len(app.get(CART, **owner).json()) == 20


def test_cart_quote_uses_current_prices_and_an_owner_bound_revision(
    sign_in: Callable[..., str],
) -> None:
    first_token, second_token = (sign_in(make_phone(phone)) for phone in (967, 968))
    first, second = bearer(first_token), bearer(second_token)
    app = Client()
    quote = f"{CART}/quote"
    paid, free, unpriced = CatalogProduct.objects.bulk_create(
        [
            CatalogProduct(
                title=f"Fixture {index}", kind="book", price_rial=price, published_at=timezone.now()
            )
            for index, price in enumerate((15000, 0, None))
        ]
    )
    assert app.get(quote, **first).json() == {"items": [], "subtotal_rial": None, "revision": None}

    def save(row: CatalogProduct, quantity: int, owner: str) -> None:
        assert (
            app.put(f"{CART}/{row.pk}", {"quantity": quantity}, JSON, **bearer(owner)).status_code
            == 204
        )

    for owner in (first_token, second_token):
        save(paid, 2, owner)
        save(free, 3, owner)
    response = app.get(quote, **first)
    assert response["Cache-Control"] == "no-store"
    amounts = response.json()
    assert amounts["subtotal_rial"] == 30000 and len(amounts["revision"]) == 64
    assert [line["line_total_rial"] for line in amounts["items"]] == [30000, 0]
    assert app.get(quote, **first).json() == amounts
    assert app.get(quote, **second).json()["revision"] != amounts["revision"]

    save(paid, 3, first_token)
    updated = app.get(quote, **first).json()
    assert updated["subtotal_rial"] == 45000 and updated["revision"] != amounts["revision"]
    CatalogProduct.objects.filter(pk=paid.pk).update(price_rial=16000)
    changed = app.get(quote, **first).json()
    assert changed["subtotal_rial"] == 48000 and changed["revision"] != updated["revision"]
    save(unpriced, 1, first_token)
    incomplete = app.get(quote, **first).json()
    assert incomplete["subtotal_rial"] is None and incomplete["revision"] is None
    assert incomplete["items"][-1]["line_total_rial"] is None
    assert app.delete(f"{CART}/{unpriced.pk}", **first).status_code == 204
    CatalogProduct.objects.filter(pk=paid.pk).update(published_at=None)
    withdrawn = app.get(quote, **first).json()
    assert withdrawn["subtotal_rial"] is None and withdrawn["revision"] is None
    assert withdrawn["items"][0]["title"] is None
