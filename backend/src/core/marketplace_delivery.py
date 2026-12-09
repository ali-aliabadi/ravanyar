"""Delivery tracking for verified marketplace test orders."""

import json
from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import F, QuerySet
from django.utils import timezone

from core import marketplace_orders, zarinpal
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import (
    Account,
    CatalogOrderSandboxPayment,
    CatalogProduct,
    CatalogSeller,
    OrderPaymentStatus,
    Purpose,
    Role,
)
from core.verification import require_role

type Stage = Literal["dispatched", "delivered"]
type DeliveryStatus = Literal["awaiting", "dispatched", "delivered", "cancelled"]


def _attribution_location(order: CatalogOrderSandboxPayment) -> bytes:
    return aad("core_catalogordersandboxpayment", "demo_seller_totals", order.pk)


def _seller_subtotals(contents: marketplace_orders.DraftSnapshot) -> dict[str, int]:
    lines = {line["id"]: line["line_total_rial"] for line in contents["items"]}
    products = CatalogProduct.objects.filter(pk__in=lines, seller_profile_id__isnull=False)
    totals: dict[str, int] = {}
    for product_id, seller_id in products.values_list("pk", "seller_profile_id"):
        key = str(seller_id)
        totals[key] = totals.get(key, 0) + lines[str(product_id)]
    return totals


def _update_seller_totals(totals: dict[str, int], step: Literal[-1, 1]) -> None:
    for seller_id, amount in sorted(totals.items()):
        CatalogSeller.objects.filter(pk=seller_id).update(
            demo_order_count=F("demo_order_count") + step,
            demo_order_total_rial=F("demo_order_total_rial") + step * amount,
        )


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
    order = CatalogOrderSandboxPayment(
        draft=draft,
        status=OrderPaymentStatus.VERIFIED,
        verified_at=now,
        expires_at=now,
        demo=True,
    )
    totals = _seller_subtotals(snapshot)
    if totals:
        order.demo_seller_totals_ct = seal(
            owner, _attribution_location(order), json.dumps(totals).encode()
        )
    order.save(force_insert=True)
    _update_seller_totals(totals, 1)
    return order.pk


def _verified() -> QuerySet[CatalogOrderSandboxPayment]:
    return CatalogOrderSandboxPayment.objects.filter(
        status=OrderPaymentStatus.VERIFIED,
        gateway_mode=zarinpal.Mode.SANDBOX,
        verified_at__isnull=False,
        draft__client__is_active=True,
    )


def queue(
    admin: Account, status: DeliveryStatus | None = None
) -> QuerySet[CatalogOrderSandboxPayment]:
    require_role(admin, Role.ADMIN)
    rows = _verified().only(
        "id", "verified_at", "dispatched_at", "delivered_at", "cancelled_at", "demo"
    )
    if status == "cancelled":
        return rows.filter(cancelled_at__isnull=False).order_by("-cancelled_at", "-id")
    rows = rows.filter(cancelled_at__isnull=True).order_by("-verified_at", "-id")
    if status == "awaiting":
        return rows.filter(dispatched_at__isnull=True)
    if status == "dispatched":
        return rows.filter(dispatched_at__isnull=False, delivered_at__isnull=True)
    if status == "delivered":
        return rows.filter(delivered_at__isnull=False)
    return rows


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
        .only("cancelled_at", "dispatched_at", "demo_seller_totals_ct", "draft_id")
        .first()
    )
    if order is None:
        raise NotFoundError
    if not marketplace_orders.demo_enabled(owner) or order.dispatched_at is not None:
        raise WrongStateError
    if order.cancelled_at is None:
        if order.demo_seller_totals_ct is not None:
            grant = authorize(owner, owner, Purpose.MARKETPLACE_ORDER, resource=order.draft_id)
            totals: dict[str, int] = json.loads(
                unseal(
                    grant, owner, _attribution_location(order), bytes(order.demo_seller_totals_ct)
                )
            )
            _update_seller_totals(totals, -1)
        order.cancelled_at = timezone.now()
        order.save(update_fields=["cancelled_at"])
