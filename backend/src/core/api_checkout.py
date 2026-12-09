from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field

from core import appointment_payment_reviews, checkout, zarinpal
from core.auth import bearer, current
from core.models import BookingStatus, Checkout, CheckoutStatus

router = Router()


class AppointmentCheckoutIn(Schema):
    slot_id: UUID
    expected_amount: Annotated[int, Field(strict=True, gt=0)] | None = None


class AppointmentCheckoutStarted(Schema):
    id: UUID
    amount: int
    payment_url: str


class ResultOut(Schema):
    status: CheckoutStatus
    expires_at: datetime
    booking_id: UUID | None
    reference: str | None
    reviewed_at: datetime | None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX


class PendingCheckout(Schema):
    id: UUID
    amount: int
    created_at: datetime
    expires_at: datetime
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX


class ReceiptSummary(Schema):
    id: UUID
    amount: int
    status: CheckoutStatus
    created_at: datetime
    verified_at: datetime | None
    reviewed_at: datetime | None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX


class RefundReview(Schema):
    version: str
    notice: str
    requested_at: datetime | None
    reviewed_at: datetime | None


class RefundReviewIn(Schema):
    version: str = Field(max_length=32)


class ReceiptDetail(ReceiptSummary):
    reference: str
    booking_start_at: datetime | None
    refund_review: RefundReview | None = None


class AppointmentPaymentReview(Schema):
    id: UUID
    amount: int
    verified_at: datetime
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    can_reconcile: bool = False
    refund_requested_at: datetime | None = None


class LivePaymentReconciliation(Schema):
    id: UUID
    amount: int
    verified_at: datetime
    reference: str
    refund_requested_at: datetime | None = None


@router.get(zarinpal.BROWSER_RETURN_PATH.removeprefix("/api"), auth=None)
def browser_return(
    request: HttpRequest,
    checkout: UUID | None = None,
    status: str | None = None,
    learning_checkout: UUID | None = None,
    workshop_checkout: UUID | None = None,
    marketplace_checkout: UUID | None = None,
) -> HttpResponse:
    destination = "/#bookings"
    routes = (
        (checkout, "/#bookings/checkout"),
        (learning_checkout, "/#marketplace/learning-packs/purchases"),
        (workshop_checkout, "/#workshops/payments"),
        (marketplace_checkout, "/#marketplace/orders/live-payment"),
    )
    links = [(identity, path) for identity, path in routes if identity is not None]
    enabled = zarinpal.live_enabled() or (checkout is not None and zarinpal.enabled())
    if len(links) == 1 and enabled:
        identity, path = links[0]
        step = "return" if status == "OK" else "cancelled"
        destination = f"{path}/{identity}/{step}"
    response = HttpResponseRedirect(destination, status=303)
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


@router.post("/bookings/checkouts", response={201: AppointmentCheckoutStarted})
def start(
    request: HttpRequest, response: HttpResponse, payload: AppointmentCheckoutIn
) -> Status[AppointmentCheckoutStarted]:
    response["Cache-Control"] = "no-store"
    intent, authority = checkout.start(
        current(request).account, payload.slot_id, payload.expected_amount
    )
    return Status(
        201,
        AppointmentCheckoutStarted(
            id=intent.pk,
            amount=intent.amount,
            payment_url=zarinpal.payment_url(
                authority,
                mode=zarinpal.Mode(intent.gateway_mode),
            ),
        ),
    )


@router.post("/bookings/checkouts/{checkout_id}/verify", response=ResultOut, exclude_defaults=True)
def verify(request: HttpRequest, response: HttpResponse, checkout_id: UUID) -> ResultOut:
    response["Cache-Control"] = "no-store"
    intent, reference = checkout.verify(current(request).account, checkout_id)
    return ResultOut(
        status=CheckoutStatus(intent.status),
        expires_at=intent.expires_at,
        booking_id=intent.booking_id,
        reference=reference,
        reviewed_at=intent.reviewed_at,
        gateway_mode=zarinpal.Mode(intent.gateway_mode),
    )


@router.get("/me/pending-payment-checkouts", response=list[PendingCheckout], exclude_defaults=True)
@paginate(PageNumberPagination, page_size=20)
def pending(request: HttpRequest, response: HttpResponse) -> QuerySet[Checkout]:
    response["Cache-Control"] = "no-store"
    return checkout.pending_checkouts(current(request).account)


@router.get("/me/payment-receipts", response=list[ReceiptSummary], exclude_defaults=True)
@paginate(PageNumberPagination, page_size=20)
def receipts(request: HttpRequest, response: HttpResponse) -> QuerySet[Checkout]:
    response["Cache-Control"] = "no-store"
    return checkout.receipts(current(request).account)


@router.get("/me/payment-receipts/{checkout_id}", response=ReceiptDetail, exclude_defaults=True)
def receipt(request: HttpRequest, response: HttpResponse, checkout_id: UUID) -> ReceiptDetail:
    response["Cache-Control"] = "no-store"
    record, reference = checkout.receipt(current(request).account, checkout_id)
    summary = ReceiptSummary.model_validate(record, from_attributes=True)
    booking = record.booking
    start_at = booking.slot.start_at if booking and booking.status == BookingStatus.BOOKED else None
    refund = appointment_payment_reviews.refund_review(record)
    return ReceiptDetail(
        **summary.model_dump(),
        reference=reference,
        booking_start_at=start_at,
        refund_review=RefundReview.model_validate(refund) if refund is not None else None,
    )


@router.post("/me/payment-receipts/{checkout_id}/refund-review", response={204: None})
def request_refund_review(
    request: HttpRequest, checkout_id: UUID, payload: RefundReviewIn
) -> Status[None]:
    appointment_payment_reviews.request_refund_review(
        current(request).account, checkout_id, payload.version
    )
    return Status(204, None)


@router.delete(
    "/me/payment-receipts/{checkout_id}/refund-review", response={204: None}, auth=bearer
)
def withdraw_refund_review(request: HttpRequest, checkout_id: UUID) -> Status[None]:
    appointment_payment_reviews.request_refund_review(current(request).account, checkout_id, None)
    return Status(204, None)


@router.get(
    "/admin/payment-reviews", response=list[AppointmentPaymentReview], exclude_defaults=True
)
@paginate(PageNumberPagination, page_size=20)
def payment_reviews(request: HttpRequest, response: HttpResponse) -> QuerySet[Checkout]:
    response["Cache-Control"] = "no-store"
    return appointment_payment_reviews.review_queue(current(request).account)


@router.get(
    "/admin/payment-reviews/{checkout_id}/reference",
    response=LivePaymentReconciliation,
    exclude_defaults=True,
)
def reconciliation_reference(
    request: HttpRequest, response: HttpResponse, checkout_id: UUID
) -> appointment_payment_reviews.Reconciliation:
    response["Cache-Control"] = "no-store"
    return appointment_payment_reviews.reconciliation_reference(
        current(request).account, checkout_id
    )


@router.post("/admin/payment-reviews/{checkout_id}", response={204: None})
def acknowledge(request: HttpRequest, checkout_id: UUID) -> Status[None]:
    appointment_payment_reviews.acknowledge(current(request).account, checkout_id)
    return Status(204, None)
