from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StringConstraints

from core import workshop_checkout, zarinpal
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


class WorkshopPaymentReceipt(Schema):
    id: UUID
    status: CheckoutStatus
    amount: int
    reference: str | None
    expires_at: datetime
    reviewed_at: datetime | None


class WorkshopPaymentReview(Schema):
    id: UUID
    verified_at: datetime | None


@router.post("/me/workshop-checkouts", response={201: Intent})
def start(request: HttpRequest, response: HttpResponse, payload: QuoteIn) -> Status[Intent]:
    response["Cache-Control"] = "no-store"
    identity, amount, authority = workshop_checkout.start(
        current(request).account,
        workshop_checkout.Quote(**payload.model_dump()),
    )
    return Status(
        201, Intent(id=identity, amount=amount, payment_url=zarinpal.payment_url(authority))
    )


@router.get("/me/workshop-checkouts", response=list[Summary])
@paginate(PageNumberPagination, page_size=20)
def history(request: HttpRequest, response: HttpResponse) -> QuerySet[WorkshopCheckout]:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.history(current(request).account).only(
        "id", "status", "created_at", "expires_at"
    )


@router.get("/me/workshop-checkouts/{identity}", response=WorkshopPaymentReceipt)
def receipt(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_checkout.Receipt:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.receipt(current(request).account, identity)


@router.post("/me/workshop-checkouts/{identity}/verify", response=WorkshopPaymentReceipt)
def verify(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_checkout.Receipt:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.verify(current(request).account, identity)


@router.get("/admin/workshop-payment-reviews", response=list[WorkshopPaymentReview])
@paginate(PageNumberPagination, page_size=20)
def review_queue(request: HttpRequest, response: HttpResponse) -> QuerySet[WorkshopCheckout]:
    response["Cache-Control"] = "no-store"
    return workshop_checkout.review_queue(current(request).account)


@router.post("/admin/workshop-payment-reviews/{identity}", response={204: None})
def acknowledge(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_checkout.acknowledge(current(request).account, identity)
    return Status(204, None)
