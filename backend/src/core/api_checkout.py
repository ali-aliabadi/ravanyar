from datetime import datetime
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate

from core import checkout, zarinpal
from core.auth import current
from core.models import BookingStatus, Checkout, CheckoutStatus

router = Router()


class StartIn(Schema):
    slot_id: UUID


class StartOut(Schema):
    id: UUID
    amount: int
    payment_url: str


class ResultOut(Schema):
    status: CheckoutStatus
    expires_at: datetime
    booking_id: UUID | None
    reference: str | None
    reviewed_at: datetime | None


class PendingCheckout(Schema):
    id: UUID
    amount: int
    created_at: datetime
    expires_at: datetime


class ReceiptSummary(Schema):
    id: UUID
    amount: int
    status: CheckoutStatus
    created_at: datetime
    verified_at: datetime | None
    reviewed_at: datetime | None


class ReceiptDetail(ReceiptSummary):
    reference: str
    booking_start_at: datetime | None


class PaymentReview(Schema):
    id: UUID
    amount: int
    verified_at: datetime


@router.post("/bookings/checkouts", response={201: StartOut})
def start(request: HttpRequest, response: HttpResponse, payload: StartIn) -> Status[StartOut]:
    response["Cache-Control"] = "no-store"
    intent, authority = checkout.start(current(request).account, payload.slot_id)
    return Status(
        201,
        StartOut(id=intent.pk, amount=intent.amount, payment_url=zarinpal.payment_url(authority)),
    )


@router.post("/bookings/checkouts/{checkout_id}/verify", response=ResultOut)
def verify(request: HttpRequest, response: HttpResponse, checkout_id: UUID) -> ResultOut:
    response["Cache-Control"] = "no-store"
    intent, reference = checkout.verify(current(request).account, checkout_id)
    return ResultOut(
        status=CheckoutStatus(intent.status),
        expires_at=intent.expires_at,
        booking_id=intent.booking_id,
        reference=reference,
        reviewed_at=intent.reviewed_at,
    )


@router.get("/me/pending-payment-checkouts", response=list[PendingCheckout])
@paginate(PageNumberPagination, page_size=20)
def pending(request: HttpRequest, response: HttpResponse) -> QuerySet[Checkout]:
    response["Cache-Control"] = "no-store"
    return checkout.pending_checkouts(current(request).account)


@router.get("/me/payment-receipts", response=list[ReceiptSummary])
@paginate(PageNumberPagination, page_size=20)
def receipts(request: HttpRequest, response: HttpResponse) -> QuerySet[Checkout]:
    response["Cache-Control"] = "no-store"
    return checkout.receipts(current(request).account)


@router.get("/me/payment-receipts/{checkout_id}", response=ReceiptDetail)
def receipt(request: HttpRequest, response: HttpResponse, checkout_id: UUID) -> ReceiptDetail:
    response["Cache-Control"] = "no-store"
    record, reference = checkout.receipt(current(request).account, checkout_id)
    summary = ReceiptSummary.model_validate(record, from_attributes=True)
    booking = record.booking
    start_at = booking.slot.start_at if booking and booking.status == BookingStatus.BOOKED else None
    return ReceiptDetail(**summary.model_dump(), reference=reference, booking_start_at=start_at)


@router.get("/admin/payment-reviews", response=list[PaymentReview])
@paginate(PageNumberPagination, page_size=20)
def payment_reviews(request: HttpRequest, response: HttpResponse) -> QuerySet[Checkout]:
    response["Cache-Control"] = "no-store"
    return checkout.review_queue(current(request).account)


@router.post("/admin/payment-reviews/{checkout_id}", response={204: None})
def acknowledge(request: HttpRequest, checkout_id: UUID) -> Status[None]:
    checkout.acknowledge(current(request).account, checkout_id)
    return Status(204, None)
