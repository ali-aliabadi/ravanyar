from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ADMIN = "/api/admin/marketplace"


@pytest.mark.parametrize("kind", ["insurance", "room", "opportunity"])
def test_practice_support_listings_use_the_service_directory(
    sign_in: Callable[..., str], kind: str
) -> None:
    phone = make_phone(786)
    admin = sign_in(phone)
    Account.objects.filter(phone_index=blind_index(phone)).update(role="admin")
    client = sign_in(make_phone(787))
    details = {
        "title": "معرفی آزمایشی",
        "description": "توضیح ساختگی",
        "seller_name": "ارائه‌دهندهٔ ساختگی",
        "kind": kind,
        "price_rial": 1000000,
        "service_area": "ناحیهٔ آزمایشی",
        "service_mode": "in_person",
    }
    assert post(ADMIN, admin, details).status_code == 422
    created = post(ADMIN, admin, details | {"provider_url": "https://example.test/"})
    assert created.status_code == 201
    identity = created.json()["id"]
    assert post(f"{ADMIN}/{identity}/publish", admin).status_code == 204
    path = f"/api/professional-services?kind={kind}&mode=in_person"
    items = get(path, client).json()["items"]
    assert [(item["id"], item["kind"]) for item in items] == [(identity, kind)]
    assert get("/api/marketplace", client).json()["items"] == []
    response = Client().put(
        f"/api/me/marketplace-cart/{identity}",
        {"quantity": 1},
        "application/json",
        **bearer(client),
    )
    assert response.status_code == 404
