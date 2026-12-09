"""Verify encrypted marketplace drafts with the selected ZarinPal gateway."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from core import marketplace, marketplace_orders, zarinpal
from core.access import authorize, live_marketplace_reconciliation_cases, seal, unseal
from core.checkout import lock_active_client
from core.crypto import aad, blind_index
from core.errors import NotFoundError, PaymentUnavailableError, WrongStateError
from core.marketplace_orders import DraftSnapshot
from core.models import Account, CatalogOrderSandboxPayment, OrderPaymentStatus, Purpose, Role
from core.verification import require_role

HOLD = timedelta(minutes=10)


@dataclass(frozen=True)
class Receipt:
    id: UUID
    draft_id: UUID
    amount: int
    status: OrderPaymentStatus
    reference: str | None
    expires_at: datetime
    reviewed_at: datetime | None
    dispatched_at: datetime | None = None
    delivered_at: datetime | None = None


@dataclass(frozen=True)
class Reconciliation:
    id: UUID
    amount: int
    verified_at: datetime
    reference: str


def _location(payment: CatalogOrderSandboxPayment, field: str) -> bytes:
    return aad("core_catalogordersandboxpayment", field, payment.pk)


def _read(actor: Account, payment: CatalogOrderSandboxPayment, field: str, encrypted: bytes) -> str:
    owner = payment.draft.client
    grant = authorize(actor, owner, Purpose.MARKETPLACE_ORDER, resource=payment.pk)
    return unseal(grant, owner, _location(payment, field), encrypted).decode()


def _listed(snapshot: DraftSnapshot) -> bool:
    quoted = {row["id"]: (row["title"], row["price_rial"]) for row in snapshot["items"]}
    product_rows = (
        marketplace.browse(None)
        .filter(pk__in=quoted)
        .order_by("pk")
        .select_for_update(no_key=True)
        .only("id", "title", "price_rial")
    )
    return {str(row.pk): (row.title, row.price_rial) for row in product_rows} == quoted


def _owned(client: Account, identity: UUID) -> CatalogOrderSandboxPayment:
    require_role(client, Role.CLIENT)
    row = (
        CatalogOrderSandboxPayment.objects.select_related("draft__client")
        .filter(pk=identity, draft__client=client, draft__client__is_active=True)
        .first()
    )
    if row is None:
        raise NotFoundError
    return row


@transaction.atomic
def _reserve(
    client: Account, identity: UUID, mode: zarinpal.Mode, expected_amount: int | None
) -> tuple[CatalogOrderSandboxPayment, int, bool]:
    owner = marketplace_orders.lock_owner(client)
    draft = marketplace_orders.owned_draft(owner, identity)
    snapshot = marketplace_orders.snapshot(owner, draft)
    amount = snapshot["subtotal_rial"]
    if (
        amount < zarinpal.MIN_AMOUNT
        or (mode == zarinpal.Mode.LIVE and amount != expected_amount)
        or not _listed(snapshot)
    ):
        raise WrongStateError
    now = timezone.now()
    row = CatalogOrderSandboxPayment.objects.filter(draft=draft).first()
    gateway_account = zarinpal.account_fingerprint(mode)
    if row is None:
        return (
            CatalogOrderSandboxPayment.objects.create(
                draft=draft,
                expires_at=now + HOLD,
                gateway_mode=mode,
                gateway_account_index=gateway_account,
            ),
            amount,
            True,
        )
    if row.gateway_mode != mode or row.gateway_account_index != gateway_account:
        raise WrongStateError
    if row.status == OrderPaymentStatus.PENDING and row.expires_at > now:
        if row.authority_ct is None:
            raise WrongStateError
        return row, amount, False
    if row.authority_ct is not None or row.status not in (
        OrderPaymentStatus.PENDING,
        OrderPaymentStatus.FAILED,
    ):
        raise WrongStateError
    row.status = OrderPaymentStatus.PENDING
    row.expires_at = now + HOLD
    row.save(update_fields=["status", "expires_at"])
    return row, amount, True


def _issuing(row: CatalogOrderSandboxPayment) -> dict[str, object]:
    return {
        "pk": row.pk,
        "expires_at": row.expires_at,
        "status": OrderPaymentStatus.PENDING,
        "authority_ct": None,
    }


@transaction.atomic
def _record_authority(client: Account, row: CatalogOrderSandboxPayment, authority: str) -> None:
    owner = marketplace_orders.lock_owner(client)
    updated = CatalogOrderSandboxPayment.objects.filter(**_issuing(row)).update(
        authority_ct=seal(owner, _location(row, "authority"), authority.encode()),
        authority_index=blind_index(f"marketplace-{row.gateway_mode}:authority:{authority}"),
    )
    if not updated:
        raise WrongStateError


def start(
    client: Account,
    identity: UUID,
    *,
    mode: zarinpal.Mode = zarinpal.Mode.SANDBOX,
    expected_amount: int | None = None,
) -> tuple[UUID, int, str]:
    require_role(client, Role.CLIENT)
    if zarinpal.marketplace_mode() != mode:
        raise WrongStateError
    row, amount, fresh = _reserve(client, identity, mode, expected_amount)
    if not fresh:
        assert row.authority_ct is not None
        return row.pk, amount, _read(client, row, "authority", bytes(row.authority_ct))
    callback = zarinpal.return_url(mode, "marketplace_checkout", row.pk)
    try:
        authority = zarinpal.request_payment(amount, callback, mode=mode)
        _record_authority(client, row, authority)
    except (PaymentUnavailableError, IntegrityError) as error:
        CatalogOrderSandboxPayment.objects.filter(**_issuing(row)).update(
            status=OrderPaymentStatus.FAILED
        )
        raise PaymentUnavailableError from error
    return row.pk, amount, authority


@transaction.atomic
def _finalize(
    client: Account, identity: UUID, snapshot: DraftSnapshot, reference: str
) -> CatalogOrderSandboxPayment:
    owner = marketplace_orders.lock_owner(client)
    row = _owned(owner, identity)
    if row.status != OrderPaymentStatus.PENDING:
        return row
    now = timezone.now()
    row.reference_ct = seal(owner, _location(row, "reference"), reference.encode())
    row.reference_index = blind_index(f"marketplace-{row.gateway_mode}:reference:{reference}")
    row.verified_at = now
    row.status = (
        OrderPaymentStatus.VERIFIED
        if now < row.expires_at and _listed(snapshot)
        else OrderPaymentStatus.REVIEW
    )
    row.save(update_fields=["reference_ct", "reference_index", "verified_at", "status"])
    return row


def receipt(
    client: Account,
    identity: UUID,
    *,
    verify: bool = False,
    mode: zarinpal.Mode = zarinpal.Mode.SANDBOX,
) -> Receipt:
    row = _owned(client, identity)
    if row.gateway_mode != mode:
        raise NotFoundError
    snapshot = marketplace_orders.snapshot(client, row.draft)
    amount = snapshot["subtotal_rial"]
    if verify and not zarinpal.can_verify(mode, row.gateway_account_index):
        raise WrongStateError
    if verify and row.status == OrderPaymentStatus.PENDING and row.authority_ct is not None:
        authority = _read(client, row, "authority", bytes(row.authority_ct))
        verified = zarinpal.verify_payment(amount, authority, mode=mode)
        if verified is not None:
            try:
                row = _finalize(client, identity, snapshot, verified)
            except IntegrityError as error:
                raise PaymentUnavailableError from error
    reference = (
        _read(client, row, "reference", bytes(row.reference_ct)) if row.reference_ct else None
    )
    return Receipt(
        row.pk,
        row.draft_id,
        amount,
        OrderPaymentStatus(row.status),
        reference,
        row.expires_at,
        row.reviewed_at,
        row.dispatched_at,
        row.delivered_at,
    )


def _unmatched() -> QuerySet[CatalogOrderSandboxPayment]:
    return CatalogOrderSandboxPayment.objects.filter(
        status=OrderPaymentStatus.REVIEW, verified_at__isnull=False
    )


def review_queue(admin: Account) -> QuerySet[CatalogOrderSandboxPayment]:
    require_role(admin, Role.ADMIN)
    return (
        _unmatched()
        .filter(reviewed_at=None)
        .annotate(
            can_reconcile=Exists(live_marketplace_reconciliation_cases().filter(pk=OuterRef("pk")))
        )
        .only("id", "verified_at", "gateway_mode")
        .order_by("verified_at", "id")
    )


@transaction.atomic
def reconciliation_reference(admin: Account, identity: UUID) -> Reconciliation:
    require_role(admin, Role.ADMIN)
    eligible = live_marketplace_reconciliation_cases().filter(pk=identity)
    owner = eligible.values_list("draft__client_id", flat=True).first()
    if owner is None:
        raise NotFoundError
    client = lock_active_client(owner)
    case = (
        eligible.select_related("draft")
        .select_for_update(of=("self",))
        .only("id", "verified_at", "reference_ct", "draft__snapshot_ct")
        .first()
    )
    if case is None or case.reference_ct is None or case.verified_at is None:
        raise NotFoundError
    grant = authorize(admin, client, Purpose.MARKETPLACE_PAYMENT_RECONCILE, resource=case.pk)
    raw = unseal(
        grant,
        client,
        marketplace_orders.snapshot_location(case.draft),
        bytes(case.draft.snapshot_ct),
    )
    snapshot: DraftSnapshot = json.loads(raw)
    reference = unseal(
        grant, client, _location(case, "reference"), bytes(case.reference_ct)
    ).decode()
    return Reconciliation(case.pk, snapshot["subtotal_rial"], case.verified_at, reference)


@transaction.atomic
def acknowledge(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    case = _unmatched().select_for_update().only("reviewed_at").filter(pk=identity).first()
    if case is None:
        raise NotFoundError
    if case.reviewed_at is None:
        case.reviewed_at = timezone.now()
        case.reviewed_by = admin
        case.save(update_fields=["reviewed_at", "reviewed_by"])
