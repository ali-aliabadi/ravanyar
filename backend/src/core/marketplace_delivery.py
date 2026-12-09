"""Delivery tracking for verified marketplace test orders."""

from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import marketplace_orders, zarinpal
from core.errors import NotFoundError, WrongStateError
from core.models import Account, CatalogOrderSandboxPayment, OrderPaymentStatus, Role
from core.verification import require_role

type Stage = Literal["dispatched", "delivered"]


@transaction.atomic
def create_demo(client: Account, draft_id: UUID, expected_amount: int) -> UUID:
    owner = marketplace_orders.lock_owner(client)
    if not marketplace_orders.demo_enabled(owner):
        raise WrongStateError
    draft = marketplace_orders.owned_draft(owner, draft_id)
    snapshot = marketplace_orders.snapshot(owner, draft)
    if snapshot["subtotal_rial"] != expected_amount:
        raise WrongStateError
    existing = CatalogOrderSandboxPayment.objects.filter(draft=draft).first()
    if existing is not None:
        if existing.demo:
            return existing.pk
        raise WrongStateError
    if not marketplace_orders.offer_current(snapshot):
        raise WrongStateError
    now = timezone.now()
    return CatalogOrderSandboxPayment.objects.create(
        draft=draft,
        status=OrderPaymentStatus.VERIFIED,
        verified_at=now,
        expires_at=now,
        demo=True,
    ).pk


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
        .filter(cancelled_at__isnull=True)
        .only("id", "verified_at", "dispatched_at", "delivered_at", "demo")
        .order_by("-verified_at", "-id")
    )


@transaction.atomic
def advance(admin: Account, identity: UUID, stage: Stage) -> None:
    require_role(admin, Role.ADMIN)
    order = (
        _verified()
        .filter(pk=identity, cancelled_at__isnull=True)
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


@transaction.atomic
def cancel_demo(client: Account, identity: UUID) -> None:
    owner = marketplace_orders.lock_owner(client)
    order = (
        _verified()
        .filter(pk=identity, demo=True, draft__client=owner)
        .select_for_update(of=("self",))
        .only("cancelled_at", "dispatched_at")
        .first()
    )
    if order is None:
        raise NotFoundError
    if not marketplace_orders.demo_enabled(owner) or order.dispatched_at is not None:
        raise WrongStateError
    if order.cancelled_at is None:
        order.cancelled_at = timezone.now()
        order.save(update_fields=["cancelled_at"])
