"""Delivery tracking for verified marketplace test orders."""

from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import zarinpal
from core.errors import NotFoundError, WrongStateError
from core.models import Account, CatalogOrderSandboxPayment, OrderPaymentStatus, Role
from core.verification import require_role

type Stage = Literal["dispatched", "delivered"]


def _verified() -> QuerySet[CatalogOrderSandboxPayment]:
    return CatalogOrderSandboxPayment.objects.filter(
        status=OrderPaymentStatus.VERIFIED,
        gateway_mode=zarinpal.Mode.SANDBOX,
        verified_at__isnull=False,
        draft__client__is_active=True,
    )


def queue(admin: Account) -> QuerySet[CatalogOrderSandboxPayment]:
    require_role(admin, Role.ADMIN)
    return (
        _verified()
        .only("id", "verified_at", "dispatched_at", "delivered_at")
        .order_by("-verified_at", "-id")
    )


@transaction.atomic
def advance(admin: Account, identity: UUID, stage: Stage) -> None:
    require_role(admin, Role.ADMIN)
    order = (
        _verified()
        .filter(pk=identity)
        .select_for_update(of=("self",))
        .only("dispatched_at", "delivered_at")
        .first()
    )
    if order is None:
        raise NotFoundError
    if stage == "dispatched":
        if order.dispatched_at is None:
            order.dispatched_at = timezone.now()
            order.save(update_fields=["dispatched_at"])
        return
    if order.dispatched_at is None:
        raise WrongStateError
    if order.delivered_at is None:
        order.delivered_at = max(order.dispatched_at, timezone.now())
        order.save(update_fields=["delivered_at"])
