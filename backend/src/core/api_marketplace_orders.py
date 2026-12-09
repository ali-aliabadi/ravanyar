from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, StringConstraints

from core import marketplace_delivery, marketplace_orders, marketplace_sandbox, zarinpal
from core.api_marketplace import CartQuoteLine
from core.auth import current
from core.models import CatalogOrderDraft, CatalogOrderSandboxPayment, OrderPaymentStatus

router = Router()


class MarketplaceOrderDraftIn(Schema):
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class AcceptOrderAmount(Schema):
    expected_amount: Annotated[int, Field(strict=True, ge=zarinpal.MIN_AMOUNT)]


class DraftId(Schema):
    id: UUID


class DraftDate(DraftId):
    created_at: datetime


class DraftOut(DraftDate):
    items: list[CartQuoteLine]
    subtotal_rial: int
    sandbox_payment_id: UUID | None
    sandbox_can_start: bool
    can_delete: bool
    live_payment_id: UUID | None = None
    live_can_start: bool = False
    can_repeat: bool = False
    demo_can_create: bool = False


class SandboxStart(Schema):
    id: UUID
    amount: int
    payment_url: str


class SandboxReceipt(Schema):
    id: UUID
    draft_id: UUID
    amount: int
    status: OrderPaymentStatus
    reference: str | None
    expires_at: datetime
    reviewed_at: datetime | None
    dispatched_at: datetime | None = None
    delivered_at: datetime | None = None
    demo: bool = False
    cancelled_at: datetime | None = None
    demo_can_cancel: bool = False


class DeliveryOut(Schema):
    id: UUID
    verified_at: datetime
    dispatched_at: datetime | None
    delivered_at: datetime | None
    demo: bool = False
    cancelled_at: datetime | None = None


class DeliveryIn(Schema):
    stage: marketplace_delivery.Stage


class MarketplacePaymentReview(Schema):
    id: UUID
    verified_at: datetime
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    can_reconcile: bool = False


class MarketplacePaymentReconciliation(Schema):
    id: UUID
    amount: int
    verified_at: datetime
    reference: str


@router.get("/me/marketplace-orders", response=list[DraftDate])
@paginate(PageNumberPagination, page_size=20)
def list_dates(request: HttpRequest, response: HttpResponse) -> QuerySet[CatalogOrderDraft]:
    response["Cache-Control"] = "no-store"
    return marketplace_orders.list_dates(current(request).account)


@router.post("/me/marketplace-orders", response={201: DraftId})
def create(
    request: HttpRequest, response: HttpResponse, payload: MarketplaceOrderDraftIn
) -> Status[DraftId]:
    response["Cache-Control"] = "no-store"
    identity = marketplace_orders.create(current(request).account, payload.revision)
    return Status(201, DraftId(id=identity))


@router.get("/me/marketplace-orders/{identity}", response=DraftOut, exclude_defaults=True)
def detail(request: HttpRequest, response: HttpResponse, identity: UUID) -> DraftOut:
    response["Cache-Control"] = "no-store"
    snapshot = marketplace_orders.open_draft(current(request).account, identity)
    return DraftOut.model_validate(snapshot)


@router.post("/me/marketplace-orders/{identity}/repeat", response={201: DraftId})
def repeat(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[DraftId]:
    response["Cache-Control"] = "no-store"
    successor = marketplace_orders.repeat(current(request).account, identity)
    return Status(201, DraftId(id=successor))


@router.delete("/me/marketplace-orders/{identity}", response={204: None})
def remove(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_orders.remove(current(request).account, identity)
    return Status(204, None)


@router.post("/me/marketplace-orders/{identity}/sandbox", response={201: SandboxStart})
def start_sandbox(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> Status[SandboxStart]:
    response["Cache-Control"] = "no-store"
    payment, amount, authority = marketplace_sandbox.start(current(request).account, identity)
    return Status(
        201, SandboxStart(id=payment, amount=amount, payment_url=zarinpal.payment_url(authority))
    )


@router.post("/me/marketplace-orders/{identity}/checkout", response={201: SandboxStart})
def start_live(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: AcceptOrderAmount
) -> Status[SandboxStart]:
    response["Cache-Control"] = "no-store"
    mode = zarinpal.Mode.LIVE
    payment, amount, authority = marketplace_sandbox.start(
        current(request).account, identity, mode=mode, expected_amount=payload.expected_amount
    )
    return Status(
        201,
        SandboxStart(
            id=payment, amount=amount, payment_url=zarinpal.payment_url(authority, mode=mode)
        ),
    )


@router.post("/me/marketplace-orders/{identity}/test-order", response={201: DraftId})
def create_test_order(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: AcceptOrderAmount
) -> Status[DraftId]:
    response["Cache-Control"] = "no-store"
    payment = marketplace_delivery.create_demo(
        current(request).account, identity, payload.expected_amount
    )
    return Status(201, DraftId(id=payment))


@router.get(
    "/me/marketplace-sandbox-payments/{identity}", response=SandboxReceipt, exclude_defaults=True
)
def payment_receipt(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> marketplace_sandbox.Receipt:
    response["Cache-Control"] = "no-store"
    return marketplace_sandbox.receipt(current(request).account, identity)


@router.post("/me/marketplace-sandbox-payments/{identity}/cancel-test-order", response={204: None})
def cancel_test_order(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_delivery.cancel_demo(current(request).account, identity)
    return Status(204, None)


@router.post(
    "/me/marketplace-sandbox-payments/{identity}/verify",
    response=SandboxReceipt,
    exclude_defaults=True,
)
def verify_sandbox(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> marketplace_sandbox.Receipt:
    response["Cache-Control"] = "no-store"
    return marketplace_sandbox.receipt(current(request).account, identity, verify=True)


@router.get("/me/marketplace-payments/{identity}", response=SandboxReceipt, exclude_defaults=True)
def live_receipt(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> marketplace_sandbox.Receipt:
    response["Cache-Control"] = "no-store"
    return marketplace_sandbox.receipt(current(request).account, identity, mode=zarinpal.Mode.LIVE)


@router.post(
    "/me/marketplace-payments/{identity}/verify", response=SandboxReceipt, exclude_defaults=True
)
def verify_live(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> marketplace_sandbox.Receipt:
    response["Cache-Control"] = "no-store"
    return marketplace_sandbox.receipt(
        current(request).account, identity, verify=True, mode=zarinpal.Mode.LIVE
    )


@router.get(
    "/admin/marketplace-payment-reviews",
    response=list[MarketplacePaymentReview],
    exclude_defaults=True,
)
@paginate(PageNumberPagination, page_size=20)
def payment_reviews(
    request: HttpRequest, response: HttpResponse
) -> QuerySet[CatalogOrderSandboxPayment]:
    response["Cache-Control"] = "no-store"
    return marketplace_sandbox.review_queue(current(request).account)


@router.get(
    "/admin/marketplace-payment-reviews/{identity}/reference",
    response=MarketplacePaymentReconciliation,
)
def reconciliation_reference(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> marketplace_sandbox.Reconciliation:
    response["Cache-Control"] = "no-store"
    return marketplace_sandbox.reconciliation_reference(current(request).account, identity)


@router.post("/admin/marketplace-payment-reviews/{identity}", response={204: None})
def acknowledge_payment(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_sandbox.acknowledge(current(request).account, identity)
    return Status(204, None)


@router.get("/admin/marketplace-delivery", response=list[DeliveryOut], exclude_defaults=True)
@paginate(PageNumberPagination, page_size=20)
def delivery_queue(
    request: HttpRequest,
    response: HttpResponse,
    status: marketplace_delivery.DeliveryStatus | None = None,
) -> QuerySet[CatalogOrderSandboxPayment]:
    response["Cache-Control"] = "no-store"
    return marketplace_delivery.queue(current(request).account, status)


@router.put("/admin/marketplace-delivery/{identity}", response={204: None})
def advance_delivery(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: DeliveryIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_delivery.advance(current(request).account, identity, payload.stage)
    return Status(204, None)
