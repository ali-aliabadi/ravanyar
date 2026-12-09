from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StringConstraints

from core import workshop_checkout, workshop_payment_reviews, zarinpal
from core.api_checkout import RefundReview, RefundReviewIn
from core.auth import current
from core.models import CheckoutStatus, WorkshopCheckout

router = Router()


class QuoteIn(Schema):
    workshop_id: UUID
    publication: AwareDatetime
    amount: Annotated[int, Field(strict=True, ge=zarinpal.MIN_AMOUNT, le=10**12)]
    version: Annotated[str, StringConstraints(max_length=32)]


class Intent(Schema):
    id: UUID
    amount: int
    payment_url: str


class Summary(Schema):
    id: UUID
    status: CheckoutStatus
    created_at: datetime
    expires_at: datetime
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    demo: bool = False


class WorkshopPaymentReceipt(Schema):
    id: UUID
    status: CheckoutStatus
    amount: int
    reference: str | None
    expires_at: datetime
    reviewed_at: datetime | None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    seat_cancelled_at: datetime | None = None
    refund_review: RefundReview | None = None
    demo: bool = False


class WorkshopPaymentReview(Schema):
    id: UUID
    verified_at: datetime | None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    can_reconcile: bool = False
    refund_requested_at: datetime | None = None


class WorkshopReconciliation(Schema):
    id: UUID
    amount: int
    verified_at: datetime
    reference: str
    refund_requested_at: datetime | None = None


@router.post("/me/workshop-checkouts", response={201: Intent})
def start(request: HttpRequest, response: HttpResponse, payload: QuoteIn) -> Status[Intent]:
    response["Cache-Control"] = "no-store"
    row, authority = workshop_checkout.start(
        current(request).account,
        workshop_checkout.Quote(**payload.model_dump()),
    )
    return Status(
        201,
        Intent(
            id=row.pk,
            amount=payload.amount,
            payment_url=zarinpal.payment_url(authority, mode=zarinpal.Mode(row.gateway_mode)),
        ),
    )


@router.post(
    "/me/workshop-checkouts/test-order",
    response={201: WorkshopPaymentReceipt},
    exclude_defaults=True,
)
def demonstrate(
    request: HttpRequest, response: HttpResponse, payload: QuoteIn
) -> Status[WorkshopPaymentReceipt]:
    response["Cache-Control"] = "no-store"
    receipt = workshop_checkout.demonstrate(
        current(request).account, workshop_checkout.Quote(**payload.model_dump())
    )
    return Status(201, WorkshopPaymentReceipt.model_validate(receipt))


@router.get("/me/workshop-checkouts", response=list[Summary], exclude_defaults=True)
@paginate(PageNumberPagination, page_size=20)
def history(request: HttpRequest, response: HttpResponse) -> QuerySet[WorkshopCheckout]:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.history(current(request).account).only(
        "id", "status", "created_at", "expires_at", "gateway_mode", "demo"
    )


@router.get(
    "/me/workshop-checkouts/{identity}", response=WorkshopPaymentReceipt, exclude_defaults=True
)
def receipt(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_checkout.Receipt:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.receipt(current(request).account, identity)


@router.post(
    "/me/workshop-checkouts/{identity}/verify",
    response=WorkshopPaymentReceipt,
    exclude_defaults=True,
)
def verify(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_checkout.Receipt:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.verify(current(request).account, identity)


@router.post("/me/workshop-checkouts/{identity}/refund-review", response={204: None})
def request_refund_review(
    request: HttpRequest, identity: UUID, payload: RefundReviewIn
) -> Status[None]:
    workshop_payment_reviews.request_refund_review(
        current(request).account, identity, payload.version
    )
    return Status(204, None)


@router.delete("/me/workshop-checkouts/{identity}/refund-review", response={204: None})
def withdraw_refund_review(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_payment_reviews.request_refund_review(current(request).account, identity, None)
    return Status(204, None)


@router.get(
    "/admin/workshop-payment-reviews", response=list[WorkshopPaymentReview], exclude_defaults=True
)
@paginate(PageNumberPagination, page_size=20)
def review_queue(request: HttpRequest, response: HttpResponse) -> QuerySet[WorkshopCheckout]:
    response["Cache-Control"] = "no-store"
    return workshop_payment_reviews.review_queue(current(request).account)


@router.get(
    "/admin/workshop-payment-reviews/{identity}/reference",
    response=WorkshopReconciliation,
    exclude_defaults=True,
)
def reconciliation(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_payment_reviews.Reconciliation:
    response["Cache-Control"] = "no-store"
    return workshop_payment_reviews.reconciliation_reference(current(request).account, identity)


@router.post("/admin/workshop-payment-reviews/{identity}", response={204: None})
def acknowledge(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_payment_reviews.acknowledge(current(request).account, identity)
    return Status(204, None)
