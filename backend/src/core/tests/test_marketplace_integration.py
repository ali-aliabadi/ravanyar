from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
ADMIN = "/api/admin/marketplace"
PUBLIC = "/api/marketplace"


def test_marketplace_catalog_requires_publication_and_labels_sponsorship(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(622))
    Account.objects.filter(phone_index=blind_index(make_phone(622))).update(role="admin")
    client = sign_in(make_phone(623))
    fields = {
        "title": "کتاب نمونه",
        "description": "معرفی محصول نمونه",
        "seller_name": "ناشر نمونه",
        "kind": "book",
        "price_rial": 200000,
        "sponsored": True,
    }
    assert post(ADMIN, client, fields).status_code == 403
    assert get(ADMIN, client).status_code == 403
    assert post(ADMIN, admin, fields | {"price_rial": -1}).status_code == 422
    response = post(ADMIN, admin, fields)
    assert response.status_code == 201
    identity = response.json()["id"]
    publish = f"{ADMIN}/{identity}/publish"
    assert get(PUBLIC, client).json()["count"] == 0
    assert post(publish, client).status_code == 403
    assert post(publish, admin).status_code == 204
    (default,) = get(PUBLIC, client).json()["items"]
    assert default == fields | {"id": identity}
    assert get(f"{PUBLIC}?kind=course", client).json()["items"] == []
    assert get(f"{PUBLIC}?kind=book", client).json()["count"] == 1
    app = Client()
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert get(PUBLIC, client).json()["items"] == []
    assert (
        app.put(
            f"{ADMIN}/{identity}", fields | {"sponsored": False}, JSON, **bearer(admin)
        ).status_code
        == 204
    )
    assert post(publish, admin).status_code == 204
    assert get(PUBLIC, client).json()["items"][0]["sponsored"] is False


def test_service_directory_requires_a_safe_provider_link(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(632))
    Account.objects.filter(phone_index=blind_index(make_phone(632))).update(role="admin")
    client = sign_in(make_phone(633))
    directory = "/api/professional-services"
    details = {
        "title": "خدمت ساختگی خانواده",
        "description": "معرفی نمونهٔ خدمات",
        "seller_name": "مرکز نمونه",
        "kind": "family",
    }
    for invalid in (
        None,
        "http://example.test/",
        "https://name@example.test/",
        "javascript:alert(1)",
    ):
        rejected = post(ADMIN, admin, details | {"provider_url": invalid})
        assert rejected.status_code == 422
    payload = details | {"provider_url": "https://example.test/family"}
    created = post(ADMIN, admin, payload)
    assert created.status_code == 201
    identity = created.json()["id"]
    assert get(directory, client).json()["count"] == 0
    assert post(f"{ADMIN}/{identity}/publish", admin).status_code == 204
    assert get(PUBLIC, client).json()["count"] == 0
    assert get(f"{directory}?kind=financial", client).json()["count"] == 0
    (actual,) = get(f"{directory}?kind=family", client).json()["items"]
    assert actual["provider_url"] == "https://example.test/family"
    assert actual["title"] == details["title"]
    assert "client" not in actual
