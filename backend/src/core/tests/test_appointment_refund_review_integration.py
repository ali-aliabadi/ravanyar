from collections.abc import Callable
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from core import zarinpal
from core.access import seal
from core.crypto import aad, blind_index
from core.models import (
    AccessLog,
    Account,
    Booking,
    BookingStatus,
    Checkout,
    CheckoutStatus,
    Purpose,
)
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_checkout_integration import PRICE, accounts

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
QUEUE = "/api/admin/payment-reviews"
HISTORY = "/api/me/bookings"


def paid_row(owner: Account, slot: UUID, mode: zarinpal.Mode) -> Checkout:
    booking = Booking.objects.create(client=owner, slot_id=slot)
    row = Checkout.objects.create(
        client=owner,
        booking=booking,
        slot_id=slot,
        amount=PRICE,
        expires_at=timezone.now(),
        status=CheckoutStatus.BOOKED,
        gateway_mode=mode,
        verified_at=timezone.now(),
        gateway_account_index=blind_index("refund-demo") if mode == zarinpal.Mode.LIVE else "",
    )
    row.reference_ct = seal(owner, aad("core_checkout", "reference", row.pk), b"251800")
    row.save(update_fields=["reference_ct"])
    return row


def reviewer(sign_in: Callable[..., str]) -> str:
    phone = make_phone(1190)
    token = sign_in(phone)
    Account.objects.filter(phone_index=blind_index(phone)).update(role="admin")
    return token


@pytest.mark.parametrize("cancelled_by", ["client", "therapist"])
def test_cancelled_live_receipt_allows_consented_refund_review(
    sign_in: Callable[..., str], cancelled_by: str
) -> None:
    therapist, client, outsider, slot, _ = accounts(sign_in)
    admin = reviewer(sign_in)
    owner = Account.objects.get(phone_index=blind_index(make_phone(972)))
    payment = paid_row(owner, UUID(slot), zarinpal.Mode.LIVE)
    receipt = f"/api/me/payment-receipts/{payment.pk}"
    request = f"{receipt}/refund-review"
    reference = f"{QUEUE}/{payment.pk}/reference"
    version = {"version": Checkout.REFUND_REVIEW_VERSION}
    app = Client()
    assert "refund_review" not in get(receipt, client).json()
    assert get(HISTORY, client).json()[0]["refund_receipt_id"] is None
    assert post(request, client, version).status_code == 404
    if cancelled_by == "client":
        assert post(f"/api/bookings/{payment.booking_id}/cancel", client).status_code == 200
    else:
        assert post(f"/api/therapist/slots/{slot}/cancel", therapist).status_code == 200
    assert get(QUEUE, admin).json()["count"] == 0
    assert get(reference, admin).status_code == 404
    available = get(receipt, client).json()
    history = get(HISTORY, client)
    assert history["Cache-Control"] == "no-store"
    assert history.json()[0]["refund_receipt_id"] == str(payment.pk)
    assert "reference" not in history.json()[0]
    assert get(HISTORY, outsider).json() == []
    assert get(HISTORY, therapist).status_code == 403
    assert available["refund_review"]["version"] == Checkout.REFUND_REVIEW_VERSION
    assert available["refund_review"]["requested_at"] is None
    assert post(request, outsider, version).status_code == 404
    assert post(request, therapist, version).status_code == 403
    assert post(request, client, {"version": "stale"}).status_code == 422
    assert post(request, client, version).status_code == 204
    assert post(request, client, version).status_code == 204
    (entry,) = get(QUEUE, admin).json()["items"]
    assert entry["can_reconcile"] is True and "reference" not in entry
    assert get(reference, client).status_code == 403
    details = get(reference, admin)
    assert details.status_code == 200 and details["Cache-Control"] == "no-store"
    assert details.json()["reference"] == "251800"
    assert details.json()["refund_requested_at"] == entry["refund_requested_at"]
    assert (
        AccessLog.objects.filter(
            subject=owner, purpose=Purpose.PAYMENT_RECONCILIATION, decision="allowed"
        ).count()
        == 1
    )
    assert app.delete(request, **bearer(client)).status_code == 204
    assert get(reference, admin).status_code == 404
    assert get(QUEUE, admin).json()["count"] == 0
    assert post(request, client, version).status_code == 204
    assert post(f"{QUEUE}/{payment.pk}", admin).status_code == 204
    assert post(f"{QUEUE}/{payment.pk}", admin).status_code == 204
    assert app.delete(request, **bearer(client)).status_code == 409
    assert get(reference, admin).status_code == 404
    completed = get(receipt, client).json()
    assert completed["refund_review"]["reviewed_at"]
    assert completed["amount"] == PRICE and completed["status"] == CheckoutStatus.BOOKED
    assert payment.booking_id is not None
    assert Booking.objects.get(pk=payment.booking_id).status == BookingStatus.CANCELLED


def test_refund_review_excludes_sandbox_and_erases_pending_requests(
    sign_in: Callable[..., str],
) -> None:
    _, client, _, earlier, later = accounts(sign_in)
    admin = reviewer(sign_in)
    owner = Account.objects.get(phone_index=blind_index(make_phone(972)))
    live = paid_row(owner, UUID(earlier), zarinpal.Mode.LIVE)
    sandbox = paid_row(owner, UUID(later), zarinpal.Mode.SANDBOX)
    for row in (live, sandbox):
        assert post(f"/api/bookings/{row.booking_id}/cancel", client).status_code == 200
    linked = {row["id"]: row["refund_receipt_id"] for row in get(HISTORY, client).json()}
    assert linked == {str(live.booking_id): str(live.pk), str(sandbox.booking_id): None}
    path = "/api/me/payment-receipts"
    version = {"version": Checkout.REFUND_REVIEW_VERSION}
    assert post(f"{path}/{sandbox.pk}/refund-review", client, version).status_code == 404
    assert post(f"{path}/{live.pk}/refund-review", client, version).status_code == 204
    assert Client().delete("/api/me", **bearer(client)).status_code == 204
    live.refresh_from_db()
    assert live.refund_requested_at is None and not live.refund_review_version
    assert get(f"{QUEUE}/{live.pk}/reference", admin).status_code == 404
    assert get(QUEUE, admin).json()["count"] == 0
