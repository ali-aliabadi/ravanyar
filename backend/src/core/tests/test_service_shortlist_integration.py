from collections.abc import Callable

import pytest
from django.conf import settings
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import AccessLog, Account, CatalogProduct, Purpose
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/service-shortlist"
DIRECTORY = "/api/professional-services"


def test_shortlist_keeps_only_current_public_details_and_is_owner_private(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(1110)
    owner = bearer(sign_in(phone, role="therapist"))
    other = bearer(sign_in(make_phone(1111)))
    admin_phone = make_phone(1112)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    http = Client()
    service = CatalogProduct.objects.create(
        title="Synthetic service",
        description="Synthetic service description",
        seller_name="Synthetic provider",
        kind="family",
        published_at=timezone.now(),
        provider_url="https://example.test/start",
    )
    book = CatalogProduct.objects.create(title="Synthetic book", kind="book")
    path = f"{PATH}/{service.pk}"
    revision = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    payload = {"revision": revision}
    assert http.get(PATH).status_code == 401
    assert http.get(PATH, **admin).status_code == 403
    assert http.put(f"{PATH}/{book.pk}", payload, "application/json", **owner).status_code == 404
    assert http.put(path, payload, "application/json", **owner).status_code == 204
    assert http.put(path, payload, "application/json", **owner).status_code == 204
    response = http.get(PATH, **owner)
    assert response["Cache-Control"] == "no-store"
    saved = response.json()
    assert len(saved) == 1
    assert saved[0]["listing"]["title"] == service.title
    assert http.get(PATH, **other).json() == []
    assert http.delete(path, **other).status_code == 204
    assert http.get(PATH, **owner).json() == saved
    account = Account.objects.get(phone_index=blind_index(phone))
    assert account.service_shortlist_ct is not None
    assert str(service.pk).encode() not in bytes(account.service_shortlist_ct)
    assert AccessLog.objects.filter(
        subject=account, actor=account, purpose=Purpose.SERVICE_SHORTLIST
    ).exists()
    CatalogProduct.objects.filter(pk=service.pk).update(provider_url="https://example.test/updated")
    assert http.get(PATH, **owner).json() == [
        {"id": str(service.pk), "listing": None, "status": "saved"}
    ]
    assert http.put(path, payload, "application/json", **owner).status_code == 409
    current = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    assert http.put(path, {"revision": current}, "application/json", **owner).status_code == 204
    assert http.get(PATH, **owner).json()[0]["listing"]["provider_url"].endswith("/updated")
    CatalogProduct.objects.filter(pk=service.pk).update(published_at=None)
    assert http.get(PATH, **owner).json() == [
        {"id": str(service.pk), "listing": None, "status": "saved"}
    ]
    assert http.delete(path, **owner).status_code == 204
    assert http.delete(path, **owner).status_code == 204
    account.refresh_from_db()
    assert account.service_shortlist_ct is None
    CatalogProduct.objects.filter(pk=service.pk).update(published_at=timezone.now())
    assert http.put(path, {"revision": current}, "application/json", **owner).status_code == 204
    assert http.delete("/api/me", **owner).status_code == 204
    account.refresh_from_db()
    assert account.service_shortlist_ct is None and account.wrapped_key is None


def test_follow_up_changes_require_an_own_current_saved_revision(
    sign_in: Callable[..., str],
) -> None:
    owner = bearer(sign_in(make_phone(1113)))
    other = bearer(sign_in(make_phone(1114)))
    http = Client()
    service = CatalogProduct.objects.create(
        title="Synthetic service",
        description="Synthetic description",
        seller_name="Synthetic provider",
        kind="legal",
        published_at=timezone.now(),
        provider_url="https://example.test/service",
    )
    saved_path = f"{PATH}/{service.pk}"
    status_path = f"{saved_path}/status"
    revision = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    payload = {"revision": revision, "status": "contacted"}
    assert http.put(status_path, payload, "application/json", **owner).status_code == 404
    assert (
        http.put(saved_path, {"revision": revision}, "application/json", **owner).status_code == 204
    )
    assert http.get(PATH, **owner).json()[0]["status"] == "saved"
    assert http.put(status_path, payload, "application/json", **other).status_code == 404
    assert (
        http.put(
            status_path, payload | {"status": "other"}, "application/json", **owner
        ).status_code
        == 422
    )
    assert http.put(status_path, payload, "application/json", **owner).status_code == 204
    assert (
        http.put(saved_path, {"revision": revision}, "application/json", **owner).status_code == 204
    )
    assert http.get(PATH, **owner).json()[0]["status"] == "contacted"
    CatalogProduct.objects.filter(pk=service.pk).update(title="Updated synthetic service")
    assert http.put(status_path, payload, "application/json", **owner).status_code == 409
    current = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    assert (
        http.put(saved_path, {"revision": current}, "application/json", **owner).status_code == 204
    )
    assert http.get(PATH, **owner).json()[0]["status"] == "saved"


def test_private_service_plan_supports_update_and_older_status_clients(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(1115)
    owner = bearer(sign_in(phone))
    other = bearer(sign_in(make_phone(1116)))
    http = Client()
    listing = CatalogProduct.objects.create(
        title="Synthetic service",
        description="Synthetic description",
        seller_name="Synthetic provider",
        kind="legal",
        provider_url="https://example.test/quote",
        published_at=timezone.now(),
    )
    path = f"{PATH}/{listing.pk}"
    status = f"{path}/status"
    revision = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    plan = {"quoted_rial": 385010, "follow_up_on": "2027-01-24"}
    base = {"revision": revision, "status": "contacted"}
    assert http.put(path, {"revision": revision}, "application/json", **owner).status_code == 204

    def save(payload: dict[str, object]) -> int:
        return http.put(status, payload, "application/json", **owner).status_code

    assert save(base | {"plan": plan | {"quoted_rial": True}}) == 422
    assert save(base | {"plan": plan | {"follow_up_on": "2027-02-30"}}) == 422
    assert save(base | {"plan": plan}) == 204
    assert http.get(PATH, **owner).json()[0]["plan"] == plan
    assert http.get(PATH, **other).json() == []
    assert save(base | {"status": "saved"}) == 204
    assert http.get(PATH, **owner).json()[0]["plan"] == plan
    raw = Account.objects.get(phone_index=blind_index(phone)).service_shortlist_ct
    assert raw is not None and b"2027-01-24" not in bytes(raw) and b"385010" not in bytes(raw)
    assert save(base | {"plan": {"quoted_rial": None, "follow_up_on": None}}) == 204
    assert "plan" not in http.get(PATH, **owner).json()[0]
    assert save(base | {"plan": plan}) == 204
    CatalogProduct.objects.filter(pk=listing.pk).update(title="Revised service")
    assert "plan" not in http.get(PATH, **owner).json()[0]
    assert save(base | {"plan": plan}) == 409
    current = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    assert http.put(path, {"revision": current}, "application/json", **owner).status_code == 204
    assert "plan" not in http.get(PATH, **owner).json()[0]


def test_demo_reservation_is_private_and_bound_to_a_current_sample_time(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    owner_phone = make_phone(1285)
    another_phone = make_phone(1286)
    owner = bearer(sign_in(owner_phone, role="therapist"))
    other = bearer(sign_in(another_phone))
    listing = CatalogProduct.objects.create(
        title="Synthetic service",
        description="Synthetic appointment demo",
        seller_name="Example provider",
        kind="family",
        provider_url="https://example.test/reserve",
        published_at=timezone.now(),
    )
    http = Client()
    shortlist = f"{PATH}/{listing.pk}"
    path = f"{shortlist}/test-reservation"
    revision = http.get(DIRECTORY, **owner).json()["items"][0]["provider_listing_revision"]
    assert (
        http.put(shortlist, {"revision": revision}, "application/json", **owner).status_code == 204
    )
    assert (
        http.put(shortlist, {"revision": revision}, "application/json", **other).status_code == 204
    )
    request = {"revision": revision, "starts_at": timezone.now().isoformat()}
    monkeypatch.setattr(settings, "PRELAUNCH", False)
    assert http.put(path, request, "application/json", **owner).status_code == 403
    monkeypatch.setattr(settings, "PRELAUNCH", True)
    monkeypatch.setattr(settings, "TEST_PHONES", frozenset({owner_phone, another_phone}))

    slots = http.get(PATH, **owner).json()[0]["demo_slots"]
    assert len(slots) == 2
    assert http.put(path, request, "application/json", **owner).status_code == 409
    assert (
        http.put(path, request | {"starts_at": slots[0]}, "application/json", **owner).status_code
        == 204
    )
    reservation = http.get(PATH, **owner).json()[0]["demo_reservation"]
    assert reservation["starts_at"] == slots[0] and reservation["state"] == "reserved"
    assert (
        http.put(path, request | {"starts_at": slots[0]}, "application/json", **owner).status_code
        == 204
    )
    assert http.get(PATH, **owner).json()[0]["demo_reservation"] == reservation
    assert "demo_reservation" not in http.get(PATH, **other).json()[0]
    cancel = f"{path}/{reservation['id']}"
    assert http.delete(cancel, **other).status_code == 404
    follow_up = {"revision": revision, "status": "saved", "plan": {"quoted_rial": None}}
    assert (
        http.put(f"{shortlist}/status", follow_up, "application/json", **owner).status_code == 204
    )
    assert http.get(PATH, **owner).json()[0]["demo_reservation"] == reservation
    assert http.delete(cancel, **owner).status_code == 204
    assert http.get(PATH, **owner).json()[0]["demo_reservation"]["state"] == "cancelled"
    assert (
        http.put(path, request | {"starts_at": slots[1]}, "application/json", **owner).status_code
        == 204
    )
    assert http.delete(cancel, **owner).status_code == 404
    with monkeypatch.context() as production:
        production.setattr(settings, "PRELAUNCH", False)
        assert "demo_slots" not in http.get(PATH, **owner).json()[0]
        assert "demo_reservation" not in http.get(PATH, **owner).json()[0]
    CatalogProduct.objects.filter(pk=listing.pk).update(title="Changed synthetic service")
    assert "demo_reservation" not in http.get(PATH, **owner).json()[0]
    assert (
        http.put(path, request | {"starts_at": slots[0]}, "application/json", **owner).status_code
        == 409
    )
