from datetime import datetime
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status

from core import checkout, zarinpal
from core.auth import current
from core.models import CheckoutStatus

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
    )
