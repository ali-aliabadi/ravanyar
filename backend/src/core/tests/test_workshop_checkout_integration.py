from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import zarinpal
from core.crypto import blind_index
from core.models import (
    AccessLog,
    Account,
    Decision,
    Purpose,
    Role,
    WorkshopCheckout,
    WorkshopRegistration,
)
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.workshop_registration import PARTICIPATION_VERSION

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
BROWSE = "/api/workshops"
OWN = "/api/therapist/workshops"
PATH = "/api/me/workshop-checkouts"
PRICE = 120_000
AUTHORITY = "S" + "r" * 35
RETURN = "https://ravanyar.example/"
REFERENCE = "871234"
MERCHANT = "00000000-0000-0000-0000-000000000202"


def listing(sign_in: Callable[..., str]) -> tuple[str, str, str, str, dict[str, object]]:
    organizer = therapist(sign_in, 904)
    buyer, other = (sign_in(make_phone(fake)) for fake in (905, 906))
    start = timezone.now() + timedelta(days=1)
    identity = post(
        OWN,
        organizer,
        {
            "title": "کارگاه نمونه",
            "description": "متن ساختگی",
            "delivery": "online",
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=1)).isoformat(),
            "capacity": 1,
            "price_rial": PRICE,
        },
    ).json()["id"]
    publish = f"{OWN}/{identity}/publish"
    assert post(publish, organizer).status_code == 204
    row = get(BROWSE, buyer).json()["items"][0]
    quote = {
        "workshop_id": identity,
        "publication": row["published_at"],
        "amount": PRICE,
        "version": PARTICIPATION_VERSION,
    }
    return organizer, buyer, other, publish, quote


@override_settings(PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=RETURN)
def test_workshop_checkout_holds_exact_offer_and_confirms_one_private_seat(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, buyer, other, _, quote = listing(sign_in)
    calls: list[tuple[int, str]] = []

    def request(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        calls.append((amount, callback))
        return AUTHORITY

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str:
        assert mode == zarinpal.Mode.SANDBOX
        assert (amount, authority) == (PRICE, AUTHORITY)
        return REFERENCE

    monkeypatch.setattr("core.zarinpal.request_payment", request)
    monkeypatch.setattr("core.zarinpal.verify_payment", verify)
    with override_settings(PRELAUNCH=False):
        assert post(PATH, buyer, quote).status_code == 409
    assert post(PATH, organizer, quote).status_code == 403
    assert post(PATH, buyer, quote | {"amount": PRICE + 1}).status_code == 409
    assert post(PATH, buyer, quote | {"version": "old"}).status_code == 422
    attempt = post(PATH, buyer, quote)
    assert attempt.status_code == 201 and attempt["Cache-Control"] == "no-store"
    intent = attempt.json()
    identity = intent["id"]
    assert calls == [(PRICE, f"{RETURN}?workshop_checkout={identity}")]
    assert intent["payment_url"].endswith(AUTHORITY)
    assert post(PATH, buyer, quote).json() == intent
    assert post(PATH, other, quote).status_code == 409
    buyer_row = get(BROWSE, buyer).json()["items"][0]
    other_row = get(BROWSE, other).json()["items"][0]
    assert buyer_row["checkout_on_hold"] is True
    assert other_row["checkout_on_hold"] is False and other_row["seats_remaining"] == 0
    assert get(f"{PATH}/{identity}", other).status_code == 404
    assert post(f"{PATH}/{identity}/verify", other).status_code == 404
    instructions = f"{BROWSE}/{quote['workshop_id']}/instructions"
    assert get(instructions, buyer).status_code == 404
    assert not WorkshopRegistration.objects.exists()
    verified = post(f"{PATH}/{identity}/verify", buyer).json()
    assert verified["status"] == "booked" and verified["reference"] == REFERENCE
    assert post(f"{PATH}/{identity}/verify", buyer).json() == verified
    assert get(instructions, buyer).status_code == 200
    assert get(instructions, other).status_code == 404
    assert get(PATH, other).json()["items"] == []
    row = WorkshopCheckout.objects.get(pk=identity)
    assert row.reference_ct is not None and REFERENCE.encode() not in bytes(row.reference_ct)
    assert row.authority_ct is not None and AUTHORITY.encode() not in bytes(row.authority_ct)
    assert WorkshopRegistration.objects.count() == 1
    assert Client().delete("/api/me", **bearer(buyer)).status_code == 204
    assert not WorkshopCheckout.objects.exists()
    assert not WorkshopRegistration.objects.exists()


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=f"{RETURN}api/payments/zarinpal/return",
    ZARINPAL_LIVE_WORKSHOP_CHECKOUT=True,
)
def test_paid_receipts_keep_cancellations_across_rebooking_and_withdrawal(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, buyer, other, publish, quote = listing(sign_in)
    authorities = iter(["A" + code * 35 for code in ("r", "s")])
    references = iter([REFERENCE, "871239"])
    monkeypatch.setattr(zarinpal, "request_payment", lambda *args, mode: next(authorities))
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *args, mode: next(references))
    first = post(PATH, buyer, quote).json()["id"]
    receipt = f"{PATH}/{first}"
    assert post(f"{receipt}/verify", buyer).json()["status"] == "booked"
    action = f"{BROWSE}/{quote['workshop_id']}/registration"
    app = Client()
    assert app.delete(action, **bearer(other)).status_code == 404
    assert "seat_cancelled_at" not in get(receipt, buyer).json()
    assert app.delete(action, **bearer(buyer)).status_code == 204
    assert app.delete(action, **bearer(buyer)).status_code == 204
    first_cancellation = get(receipt, buyer).json()["seat_cancelled_at"]
    assert get(receipt, buyer).json()["status"] == "booked"
    assert get(receipt, organizer).status_code == 403
    assert get(receipt, other).status_code == 404
    second = post(PATH, buyer, quote).json()["id"]
    new_receipt = f"{PATH}/{second}"
    assert second != first
    assert post(f"{new_receipt}/verify", buyer).json()["status"] == "booked"
    assert "seat_cancelled_at" not in get(new_receipt, buyer).json()
    assert app.delete(publish, **bearer(organizer)).status_code == 204
    assert get(new_receipt, buyer).json()["seat_cancelled_at"] > first_cancellation
    assert get(receipt, buyer).json()["seat_cancelled_at"] == first_cancellation


@override_settings(PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=RETURN)
def test_expired_or_withdrawn_checkout_can_never_overbook(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, buyer, other, publish, quote = listing(sign_in)
    authorities = iter((AUTHORITY, "S" + "z" * 35))
    monkeypatch.setattr(zarinpal, "request_payment", lambda *_args, mode: next(authorities))
    monkeypatch.setattr(
        "core.zarinpal.verify_payment",
        lambda _amount, authority, *, mode: REFERENCE if authority == AUTHORITY else "871235",
    )
    first = post(PATH, buyer, quote).json()["id"]
    expiry = WorkshopCheckout.objects.get(pk=first).expires_at
    monkeypatch.setattr(timezone, "now", lambda: expiry + timedelta(seconds=1))
    second = post(PATH, other, quote).json()["id"]
    assert post(f"{PATH}/{first}/verify", buyer).json()["status"] == "review"
    assert Client().delete(publish, **bearer(organizer)).status_code == 204
    assert post(publish, organizer).status_code == 204
    assert post(PATH, other, quote).status_code == 409
    assert post(f"{PATH}/{second}/verify", other).json()["status"] == "review"
    assert not WorkshopRegistration.objects.exists()


@override_settings(PRELAUNCH=True, ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=RETURN)
def test_only_admins_acknowledge_unmatched_workshop_payments(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, buyer, other, publish, quote = listing(sign_in)
    admin_phone = make_phone(907)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    monkeypatch.setattr(zarinpal, "request_payment", lambda *_args, mode: AUTHORITY)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *_args, mode: REFERENCE)
    identity = post(PATH, buyer, quote).json()["id"]
    path = f"{PATH}/{identity}"
    queue = "/api/admin/workshop-payment-reviews"
    assert get(queue, admin).json()["items"] == []
    assert post(f"{queue}/{identity}", admin).status_code == 404
    assert Client().delete(publish, **bearer(organizer)).status_code == 204
    assert post(f"{path}/verify", buyer).json()["status"] == "review"
    assert get(queue, other).status_code == 403
    assert post(f"{queue}/{identity}", organizer).status_code == 403
    response = get(queue, admin)
    assert response["Cache-Control"] == "no-store"
    (item,) = response.json()["items"]
    assert set(item) == {"id", "verified_at"} and item["id"] == identity and item["verified_at"]
    assert get(f"{queue}/{identity}/reference", admin).status_code == 404
    assert get(path, buyer).json()["reviewed_at"] is None
    with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID=""):
        assert post(f"{queue}/{identity}", admin).status_code == 204
        reviewed = get(path, buyer).json()
        assert reviewed["status"] == "review" and reviewed["reviewed_at"]
        assert post(f"{queue}/{identity}", admin).status_code == 204
        assert get(path, buyer).json() == reviewed
        assert get(queue, admin).json()["items"] == []
        assert get(path, admin).status_code == 403
        assert not WorkshopRegistration.objects.exists()


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=f"{RETURN}api/payments/zarinpal/return",
    ZARINPAL_LIVE_WORKSHOP_CHECKOUT=True,
)
def test_live_workshop_pins_the_quote_merchant_and_capacity(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, buyer, other, _, quote = listing(sign_in)
    live_authority = "A" + "r" * 35
    requested: list[str] = []
    checked: list[str] = []

    def request(amount: int, callback: str, *, mode: zarinpal.Mode) -> str:
        assert (amount, mode) == (PRICE, zarinpal.Mode.LIVE)
        requested.append(callback)
        return live_authority

    def verify(amount: int, authority: str, *, mode: zarinpal.Mode) -> str:
        assert (amount, authority, mode) == (PRICE, live_authority, zarinpal.Mode.LIVE)
        checked.append(authority)
        return REFERENCE

    monkeypatch.setattr(zarinpal, "request_payment", request)
    monkeypatch.setattr(zarinpal, "verify_payment", verify)
    with override_settings(PRELAUNCH=True):
        assert post(PATH, buyer, quote).status_code == 409
    assert post(PATH, buyer, quote | {"amount": PRICE + 1}).status_code == 409
    assert post(PATH, buyer, quote | {"version": "stale"}).status_code == 422
    assert requested == [] and not WorkshopCheckout.objects.exists()
    started = post(PATH, buyer, quote)
    assert started.status_code == 201
    assert get(BROWSE, buyer).json()["items"][0]["live_checkout_available"] is True
    payment = started.json()
    identity = payment["id"]
    receipt = f"{PATH}/{identity}"
    assert payment["payment_url"] == zarinpal.payment_url(live_authority, mode=zarinpal.Mode.LIVE)
    assert requested == [f"{RETURN}api/payments/zarinpal/return?workshop_checkout={identity}"]
    row = WorkshopCheckout.objects.get(pk=identity)
    assert row.gateway_mode == "live" and row.gateway_account_index
    assert MERCHANT not in row.gateway_account_index
    assert post(PATH, buyer, quote).json() == payment
    assert post(PATH, other, quote).status_code == 409
    assert post(f"{receipt}/verify", other).status_code == 404
    with override_settings(ZARINPAL_LIVE_MERCHANT_ID="another-merchant"):
        assert post(PATH, buyer, quote).status_code == 409
        assert post(f"{receipt}/verify", buyer).status_code == 503
    assert checked == [] and len(requested) == 1
    with override_settings(ZARINPAL_LIVE_WORKSHOP_CHECKOUT=False):
        assert get(BROWSE, buyer).json()["items"][0]["live_checkout_available"] is False
        assert post(PATH, buyer, quote).status_code == 409
        verified = post(f"{receipt}/verify", buyer).json()
        assert (verified["status"], verified["gateway_mode"], verified["reference"]) == (
            "booked",
            "live",
            REFERENCE,
        )
    assert get(PATH, buyer).json()["items"][0]["gateway_mode"] == "live"
    (seat,) = WorkshopRegistration.objects.all()
    assert seat.client_id == row.client_id and seat.participation_version == PARTICIPATION_VERSION
    assert post(f"{receipt}/verify", buyer).json() == verified
    assert checked == [live_authority]


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=f"{RETURN}api/payments/zarinpal/return",
    ZARINPAL_LIVE_WORKSHOP_CHECKOUT=True,
)
def test_workshop_reconciliation_exposes_live_reference_only_while_open(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, buyer, other, publish, quote = listing(sign_in)
    admin_phone = make_phone(907)
    admin = sign_in(admin_phone)
    reviewer = Account.objects.get(phone_index=blind_index(admin_phone))
    Account.objects.filter(pk=reviewer.pk).update(role=Role.ADMIN)
    monkeypatch.setattr(zarinpal, "request_payment", lambda *args, mode: "A" + "r" * 35)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *args, mode: REFERENCE)
    identity = post(PATH, buyer, quote).json()["id"]
    receipt = f"{PATH}/{identity}"
    queue = "/api/admin/workshop-payment-reviews"
    case = f"{queue}/{identity}"
    reference = f"{case}/reference"
    assert get(reference, admin).status_code == 404
    assert Client().delete(publish, **bearer(organizer)).status_code == 204
    assert post(f"{receipt}/verify", buyer).json()["status"] == "review"
    (item,) = get(queue, admin).json()["items"]
    assert item["id"] == identity and item["gateway_mode"] == "live" and item["can_reconcile"]
    assert "reference" not in item and "amount" not in item and "client_id" not in item
    assert get(reference, buyer).status_code == 403
    assert get(reference, organizer).status_code == 403
    assert post(case, other).status_code == 403
    opened = get(reference, admin)
    assert opened.status_code == 200 and opened["Cache-Control"] == "no-store"
    assert opened.json() == {
        "id": identity,
        "amount": PRICE,
        "reference": REFERENCE,
        "verified_at": item["verified_at"],
    }
    row = WorkshopCheckout.objects.get(pk=identity)
    assert (
        AccessLog.objects.filter(
            actor=reviewer,
            subject_id=row.client_id,
            purpose=Purpose.WORKSHOP_PAYMENT_RECONCILIATION,
            decision=Decision.ALLOWED,
        ).count()
        == 1
    )
    assert post(case, admin).status_code == 204
    row.refresh_from_db()
    assert row.reviewed_by_id == reviewer.pk and row.reviewed_at
    assert post(case, admin).status_code == 204
    assert get(reference, admin).status_code == 404
    assert get(queue, admin).json()["items"] == []
    assert get(receipt, buyer).json()["reference"] == REFERENCE
    assert not WorkshopRegistration.objects.exists()


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID=MERCHANT,
    ZARINPAL_LIVE_RETURN_URL=f"{RETURN}api/payments/zarinpal/return",
    ZARINPAL_LIVE_WORKSHOP_CHECKOUT=True,
)
def test_voluntary_workshop_refund_review_scopes_staff_access(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, buyer, other, _, quote = listing(sign_in)
    admin_phone = make_phone(907)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    monkeypatch.setattr(zarinpal, "request_payment", lambda *args, mode: "A" + "r" * 35)
    monkeypatch.setattr(zarinpal, "verify_payment", lambda *args, mode: REFERENCE)
    identity = post(PATH, buyer, quote).json()["id"]
    receipt = f"{PATH}/{identity}"
    request = f"{receipt}/refund-review"
    queue = "/api/admin/workshop-payment-reviews"
    reference = f"{queue}/{identity}/reference"
    acceptance = {"version": WorkshopCheckout.REFUND_REVIEW_VERSION}
    assert post(f"{receipt}/verify", buyer).json()["status"] == "booked"
    assert post(request, buyer, acceptance).status_code == 404
    app = Client()
    action = f"{BROWSE}/{quote['workshop_id']}/registration"
    assert app.delete(action, **bearer(buyer)).status_code == 204
    assert get(reference, admin).status_code == 404
    assert get(queue, admin).json()["items"] == []
    assert post(request, other, acceptance).status_code == 404
    assert post(request, buyer, {"version": "old"}).status_code == 422
    assert post(request, buyer, acceptance).status_code == 204
    requested = get(receipt, buyer).json()["refund_review"]["requested_at"]
    assert requested and post(request, buyer, acceptance).status_code == 204
    (item,) = get(queue, admin).json()["items"]
    assert item["refund_requested_at"] == requested and item["can_reconcile"] is True
    assert get(reference, buyer).status_code == 403
    assert get(reference, admin).json()["reference"] == REFERENCE
    assert app.delete(request, **bearer(buyer)).status_code == 204
    assert get(reference, admin).status_code == 404
    assert post(f"{queue}/{identity}", admin).status_code == 404
    assert get(receipt, buyer).json()["refund_review"]["requested_at"] is None
    assert post(request, buyer, acceptance).status_code == 204
    assert post(f"{queue}/{identity}", admin).status_code == 204
    assert get(reference, admin).status_code == 404
    assert get(queue, admin).json()["items"] == []
    assert app.delete(request, **bearer(buyer)).status_code == 409
    reviewed = get(receipt, buyer).json()
    assert reviewed["refund_review"]["reviewed_at"] and reviewed["status"] == "booked"
    assert reviewed["reference"] == REFERENCE and reviewed["seat_cancelled_at"]
    assert WorkshopRegistration.objects.get().cancelled_at is not None


@override_settings(PRELAUNCH=True)
def test_synthetic_workshop_checkout_reserves_and_cancels_without_payment(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, buyer, other, _, quote = listing(sign_in)
    app = Client()
    demo = f"{PATH}/test-order"

    def gateway_unexpected(*args: object, **kwargs: object) -> str:
        pytest.fail("Synthetic confirmations must stay local")

    monkeypatch.setattr(zarinpal, "request_payment", gateway_unexpected)
    monkeypatch.setattr(zarinpal, "verify_payment", gateway_unexpected)
    with override_settings(TEST_PHONES=frozenset({make_phone(905)})):
        assert get(BROWSE, buyer).json()["items"][0]["demo_checkout_available"] is True
        assert get(BROWSE, other).json()["items"][0]["demo_checkout_available"] is False
        with override_settings(PRELAUNCH=False):
            assert post(demo, buyer, quote).status_code == 409
        with override_settings(ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL=RETURN):
            assert post(demo, buyer, quote).status_code == 409

        assert post(demo, organizer, quote).status_code == 403
        assert post(demo, other, quote).status_code == 409
        assert post(demo, buyer, quote | {"amount": PRICE + 1}).status_code == 409
        assert post(demo, buyer, quote | {"version": "old"}).status_code == 422
        assert post(demo, buyer, quote | {"publication": "2000-01-01T00:00:00Z"}).status_code == 409
        created = post(demo, buyer, quote)
        assert created.status_code == 201 and created["Cache-Control"] == "no-store"
        receipt = created.json()
        identity = receipt["id"]
        assert receipt["demo"] is True and receipt["status"] == "booked"
        assert receipt["reference"] is None and "refund_review" not in receipt
        assert post(demo, buyer, quote).json() == receipt
        assert get(f"{PATH}/{identity}", other).status_code == 404

        with override_settings(TEST_PHONES=frozenset({make_phone(906)})):
            assert post(demo, other, quote).status_code == 409
        stored = WorkshopCheckout.objects.get(pk=identity)
        assert stored.authority_ct is None and stored.reference_ct is None
        assert stored.reference_index is None and stored.gateway_account_index == ""
        assert WorkshopRegistration.objects.filter(cancelled_at=None).count() == 1

        booking = f"{BROWSE}/{quote['workshop_id']}/registration"
        assert app.delete(booking, **bearer(buyer)).status_code == 204
        cancelled = get(f"{PATH}/{identity}", buyer).json()
        assert cancelled["demo"] is True and cancelled["seat_cancelled_at"]
        refund = post(f"{PATH}/{identity}/refund-review", buyer, {"version": "old"})
        assert refund.status_code == 404
        assert get(BROWSE, buyer).json()["items"][0]["seats_remaining"] == 1
        assert post(demo, buyer, quote).json()["id"] != identity
