from collections.abc import Callable
from datetime import datetime, timedelta

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.models import Account, Booking, Checkout, CheckoutStatus, Review, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
MERCHANT = "00000000-0000-0000-0000-000000000017"
RETURN = "https://ravanyar.example/"
AUTHORITY = "S" + "a" * 35
PRICE = 500_000


def accounts(sign_in: Callable[..., str]) -> tuple[str, str, str, str, str]:
    therapist = sign_in(make_phone(971), role="therapist")
    account = Account.objects.get(role="therapist")
    TherapistProfile.objects.create(
        account=account, display_name="درمانگر نمونه", status=Review.APPROVED, fee_rial=PRICE
    )
    start = timezone.now().replace(microsecond=0) + timedelta(days=3)
    earlier = post("/api/therapist/slots", therapist, {"start_at": start.isoformat()}).json()["id"]
    later = post(
        "/api/therapist/slots", therapist, {"start_at": (start + timedelta(days=1)).isoformat()}
    ).json()["id"]
    return therapist, sign_in(make_phone(972)), sign_in(make_phone(973)), earlier, later


@pytest.fixture
def sandbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, str]]:
    requests: list[tuple[int, str]] = []

    def start(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        requests.append((amount, callback))
        return AUTHORITY

    monkeypatch.setattr("core.zarinpal.request_payment", start)
    return requests


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_checkout_uses_server_price_and_rejects_booking_around_hold(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]]
) -> None:
    therapist, client, other, earlier, later = accounts(sign_in)
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        booked = post("/api/bookings", other, {"slot_id": earlier}).json()["id"]
    started = post("/api/bookings/checkouts", client, {"slot_id": later, "amount": 1})
    assert started.status_code == 201 and started["Cache-Control"] == "no-store"
    result = started.json()
    assert result["amount"] == PRICE
    assert result["payment_url"] == f"https://sandbox.zarinpal.com/pg/StartPay/{AUTHORITY}"
    stored = Checkout.objects.get(pk=result["id"])
    assert stored.authority_ct is not None
    assert AUTHORITY.encode() not in bytes(stored.authority_ct)
    assert stored.authority_index == blind_index(f"zarinpal-sandbox:authority:{AUTHORITY}")
    assert sandbox == [(PRICE, f"{RETURN}api/payments/zarinpal/return?checkout={result['id']}")]
    assert post("/api/bookings/checkouts", client, {"slot_id": later}).json() == result
    assert len(sandbox) == 1
    assert post("/api/bookings/checkouts", other, {"slot_id": later}).status_code == 409
    assert post("/api/bookings", other, {"slot_id": later}).status_code == 402
    assert post(f"/api/bookings/{booked}/move", other, {"slot_id": later}).status_code == 409
    assert Client().delete(f"/api/therapist/slots/{later}", **bearer(therapist)).status_code == 409
    therapist_id = Account.objects.get(role="therapist").pk
    assert get(f"/api/therapists/{therapist_id}/slots", other).json() == []


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_checkout_verifies_owner_and_replays_same_booking(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, other, _, slot = accounts(sign_in)
    checkout = post("/api/bookings/checkouts", client, {"slot_id": slot}).json()["id"]
    path = f"/api/bookings/checkouts/{checkout}/verify"
    calls: list[tuple[int, str]] = []

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str | None:
        calls.append((amount, authority))
        return "12345" if len(calls) > 1 else None

    monkeypatch.setattr("core.zarinpal.verify_payment", verify)
    assert post(path, other).status_code == 404
    assert (
        post(path, client, {"status": "OK", "reference": "invented"}).json()["status"] == "pending"
    )
    assert not Booking.objects.exists()
    verified = post(path, client).json()
    assert verified["status"] == "booked" and verified["reference"] == "12345"
    stored = Checkout.objects.get(pk=checkout)
    assert stored.reference_ct is not None
    assert b"12345" not in bytes(stored.reference_ct)
    assert stored.reference_index == blind_index("zarinpal-sandbox:reference:12345")
    assert verified["booking_id"] == str(Booking.objects.get().pk)
    assert post(path, client).json() == verified
    assert calls == [(PRICE, AUTHORITY), (PRICE, AUTHORITY)]


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_checkout_recovery_lists_only_the_owners_unverified_attempts(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, other, earlier, later = accounts(sign_in)
    identity = post("/api/bookings/checkouts", client, {"slot_id": later}).json()["id"]
    intent = Checkout.objects.get(pk=identity)
    expiry = timezone.now() - timedelta(minutes=1)
    Checkout.objects.filter(pk=identity).update(expires_at=expiry)
    for status in (CheckoutStatus.PENDING, CheckoutStatus.FAILED):
        Checkout.objects.create(
            client_id=intent.client_id,
            slot_id=earlier,
            amount=PRICE,
            expires_at=expiry,
            status=status,
        )
    verification: list[tuple[int, str]] = []

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str:
        verification.append((amount, authority))
        return "12345"

    monkeypatch.setattr("core.zarinpal.verify_payment", verify)
    path = "/api/me/pending-payment-checkouts"
    assert Client().get(path).status_code == 401
    assert get(path, therapist).status_code == 403
    assert get(path, other).json()["items"] == []
    result = get(path, client)
    assert result["Cache-Control"] == "no-store"
    (item,) = result.json()["items"]
    assert set(item) == {"id", "amount", "created_at", "expires_at"}
    assert item["id"] == identity and item["amount"] == PRICE
    assert not verification and len(sandbox) == 1
    verified = post(f"/api/bookings/checkouts/{identity}/verify", client).json()
    assert verified["status"] == "review" and verified["reference"] == "12345"
    assert not Booking.objects.exists()
    assert get(path, client).json()["items"] == []
    assert verification == [(PRICE, AUTHORITY)] and len(sandbox) == 1


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_checkout_keeps_late_reference_without_booking(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, other, _, slot = accounts(sign_in)
    checkout = post("/api/bookings/checkouts", client, {"slot_id": slot}).json()["id"]
    Checkout.objects.filter(pk=checkout).update(expires_at=timezone.now() - timedelta(minutes=1))
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        assert post("/api/bookings", other, {"slot_id": slot}).status_code == 201
    monkeypatch.setattr("core.zarinpal.verify_payment", lambda amount, authority, *, mode: "67890")
    late = post(f"/api/bookings/checkouts/{checkout}/verify", client).json()
    assert (late["status"], late["reference"], late["booking_id"]) == ("review", "67890", None)
    assert Booking.objects.count() == 1


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_account_deletion_shreds_gateway_values_and_releases_slot(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]]
) -> None:
    _, client, other, _, slot = accounts(sign_in)
    created = post("/api/bookings/checkouts", client, {"slot_id": slot}).json()
    assert Client().delete("/api/me", **bearer(client)).status_code == 204
    checkout = Checkout.objects.get(pk=created["id"])
    assert checkout.client.wrapped_key is None
    assert checkout.authority_ct is not None
    assert post(f"/api/bookings/checkouts/{checkout.pk}/verify", other).status_code == 404
    other_slots = get(f"/api/therapists/{checkout.slot.therapist_id}/slots", other).json()
    assert any(item["id"] == slot for item in other_slots)


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_receipts_remain_available_to_owner_without_the_gateway(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, other, _, slot = accounts(sign_in)
    intent = post("/api/bookings/checkouts", client, {"slot_id": slot}).json()["id"]
    path = "/api/me/payment-receipts"
    detail = f"{path}/{intent}"
    assert get(path, client).json()["items"] == []
    assert get(detail, client).status_code == 404
    monkeypatch.setattr("core.zarinpal.verify_payment", lambda amount, authority, *, mode: "76543")
    assert post(f"/api/bookings/checkouts/{intent}/verify", client).status_code == 200
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        assert get("/api/me", client).json()["has_sandbox_receipts"] is True
        assert get("/api/me", other).json()["has_sandbox_receipts"] is False
        listed = get(path, client)
        assert listed["Cache-Control"] == "no-store"
        assert listed.json()["count"] == 1
        summary = listed.json()["items"][0]
        assert summary["amount"] == PRICE and summary["verified_at"] is not None
        assert "reference" not in summary
        opened = get(detail, client)
        assert opened["Cache-Control"] == "no-store"
        fields = opened.json()
        assert datetime.fromisoformat(fields.pop("booking_start_at")) == (
            Checkout.objects.get(pk=intent).slot.start_at
        )
        assert fields == summary | {"reference": "76543"}
        assert get(detail, other).status_code == 404
        assert get(path, other).json()["items"] == []
        assert get(detail, therapist).status_code == 403


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_verified_sandbox_receipt_follows_current_booking(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, other, earlier, later = accounts(sign_in)
    checkout = post("/api/bookings/checkouts", client, {"slot_id": earlier}).json()["id"]
    verify = f"/api/bookings/checkouts/{checkout}/verify"
    calls: list[tuple[int, str]] = []

    def confirm(amount: int, authority: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        calls.append((amount, authority))
        return "67890"

    monkeypatch.setattr("core.zarinpal.verify_payment", confirm)
    original = post(verify, client).json()
    move = f"/api/bookings/{original['booking_id']}/move"
    assert post(move, other, {"slot_id": later}).status_code == 404
    assert post(move, client, {"slot_id": earlier}).status_code == 409
    assert post(verify, client).json() == original
    replacement = post(move, client, {"slot_id": later})
    assert replacement.status_code == 200
    current = replacement.json()
    assert current["id"] != original["booking_id"]
    assert post(verify, client).json() == original | {"booking_id": current["id"]}
    receipt = f"/api/me/payment-receipts/{checkout}"
    details = get(receipt, client).json()
    assert details["reference"] == "67890" and details["amount"] == PRICE
    assert details["booking_start_at"] == current["start_at"]
    assert get(receipt, other).status_code == 404
    stored = Checkout.objects.get(pk=checkout)
    assert str(stored.slot_id) == earlier and str(stored.booking_id) == current["id"]
    assert Booking.objects.get(pk=original["booking_id"]).status == "moved"
    assert post(f"/api/bookings/{current['id']}/cancel", client).status_code == 200
    assert get(receipt, client).json() == details | {"booking_start_at": None}
    assert len(sandbox) == 1 and calls == [(PRICE, AUTHORITY)]


@override_settings(
    PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT, ZARINPAL_RETURN_URL=RETURN
)
def test_only_an_admin_acknowledges_verified_unmatched_payments(
    sign_in: Callable[..., str], sandbox: list[tuple[int, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, other, _, slot = accounts(sign_in)
    admin = sign_in(make_phone(974))
    account = Account.objects.get(phone_index=blind_index(make_phone(974)))
    Account.objects.filter(pk=account.pk).update(role="admin")
    checkout_id = post("/api/bookings/checkouts", client, {"slot_id": slot}).json()["id"]
    Checkout.objects.filter(pk=checkout_id).update(expires_at=timezone.now() - timedelta(minutes=1))
    monkeypatch.setattr("core.zarinpal.verify_payment", lambda amount, authority, *, mode: "98765")
    assert (
        post(f"/api/bookings/checkouts/{checkout_id}/verify", client).json()["status"] == "review"
    )
    queue = "/api/admin/payment-reviews"
    receipt = f"/api/me/payment-receipts/{checkout_id}"
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        listing = get(queue, admin)
        assert listing.status_code == 200 and listing["Cache-Control"] == "no-store"
        (row,) = listing.json()["items"]
        assert row["id"] == checkout_id and set(row) == {"id", "amount", "verified_at"}
        assert get(queue, client).status_code == 403
        assert post(f"{queue}/{checkout_id}", therapist).status_code == 403
        assert get(receipt, other).status_code == 404
        assert get(receipt, client).json()["reviewed_at"] is None
        assert post(f"{queue}/{checkout_id}", admin).status_code == 204
        assert post(f"{queue}/{checkout_id}", admin).status_code == 204
        assert get(queue, admin).json()["items"] == []
        assert get(receipt, client).json()["reviewed_at"]
    stored = Checkout.objects.get(pk=checkout_id)
    assert stored.status == "review" and stored.reviewed_by_id == account.pk
    assert not Booking.objects.exists()


@override_settings(
    PRELAUNCH=False,
    ZARINPAL_LIVE_MERCHANT_ID="test-live-merchant",
    ZARINPAL_LIVE_RETURN_URL="https://ravanyar.example/api/payments/zarinpal/return",
    ZARINPAL_LIVE_BOOKING_CHECKOUT=True,
)
def test_live_checkout_uses_confirmed_price_and_saved_provider(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, other, earlier, slot = accounts(sign_in)
    path = "/api/bookings/checkouts"
    authority = "A" + "x" * 35
    issued: list[tuple[int, str, zarinpal.Mode]] = []
    verified: list[tuple[int, str, zarinpal.Mode]] = []

    def start(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        issued.append((amount, callback, mode))
        return authority

    def verify(amount: int, stored: str, *, mode: zarinpal.Mode) -> str:
        verified.append((amount, stored, mode))
        return "91234"

    monkeypatch.setattr(zarinpal, "request_payment", start)
    monkeypatch.setattr(zarinpal, "verify_payment", verify)
    assert post("/api/bookings", client, {"slot_id": slot}).status_code == 402
    assert post(path, client, {"slot_id": slot}).json()["detail"] == "payment_amount_changed"
    amount_changed = post(path, client, {"slot_id": slot, "expected_amount": PRICE - 1})
    assert amount_changed.status_code == 409 and not Checkout.objects.exists() and not issued
    requested = {"slot_id": slot, "expected_amount": PRICE}
    intent = post(path, client, requested).json()
    identity = intent["id"]
    assert issued == [
        (
            PRICE,
            f"https://ravanyar.example/api/payments/zarinpal/return?checkout={identity}",
            zarinpal.Mode.LIVE,
        )
    ]
    assert intent["payment_url"] == f"https://payment.zarinpal.com/pg/StartPay/{authority}"
    assert post(path, client, requested).json() == intent
    assert post(path, client, requested | {"expected_amount": PRICE + 1}).status_code == 409
    record = Checkout.objects.get(pk=identity)
    assert record.gateway_mode == zarinpal.Mode.LIVE
    assert record.gateway_account_index == blind_index("zarinpal-live:merchant:test-live-merchant")
    assert record.authority_index == blind_index(f"zarinpal-live:authority:{authority}")
    verify_url = f"{path}/{identity}/verify"
    assert post(verify_url, other).status_code == 404
    with override_settings(ZARINPAL_LIVE_MERCHANT_ID="other-merchant"):
        assert post(verify_url, client).status_code == 503
    with override_settings(PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID=MERCHANT):
        assert post(verify_url, client).status_code == 503
    assert not verified and not Booking.objects.exists()
    with override_settings(ZARINPAL_LIVE_BOOKING_CHECKOUT=False):
        assert post(path, client, {"slot_id": earlier, "expected_amount": PRICE}).status_code == 409
        assert post("/api/bookings", client, {"slot_id": earlier}).status_code == 402
        result = post(verify_url, client).json()
    assert result["status"] == "booked" and result["gateway_mode"] == "live"
    assert post(verify_url, client).json() == result
    assert verified == [(PRICE, authority, zarinpal.Mode.LIVE)]
    record.refresh_from_db()
    assert record.reference_index == blind_index("zarinpal-live:reference:91234")
