"""Staff access to verified workshop payments awaiting reconciliation."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from core import zarinpal
from core.access import (
    authorize,
    cancelled_paid_workshop_seats,
    live_workshop_reconciliation_cases,
    unseal,
    workshop_refund_review_cases,
)
from core.checkout import lock_active_client
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, CheckoutStatus, Purpose, Role, WorkshopCheckout
from core.verification import require_role

REFUND_NOTICE = (
    "با ثبت درخواست، مبلغ، زمان پرداخت و شمارهٔ پیگیری کارگاه را با پشتیبانی پرداخت روان‌یار "
    "به‌اشتراک می‌گذارید. می‌توانید تا پیش از پایان بررسی درخواست را پس بگیرید."
)


@dataclass(frozen=True)
class RefundReview:
    version: str
    notice: str
    requested_at: datetime | None
    reviewed_at: datetime | None


@dataclass(frozen=True)
class Reconciliation:
    id: UUID
    amount: int
    verified_at: datetime
    reference: str
    refund_requested_at: datetime | None = None


def refund_review(row: WorkshopCheckout) -> RefundReview | None:
    if (
        row.gateway_mode != zarinpal.Mode.LIVE
        or row.status != CheckoutStatus.BOOKED
        or row.seat_cancelled_at is None
        or row.reference_ct is None
    ):
        return None
    version = WorkshopCheckout.REFUND_REVIEW_VERSION
    requested = row.refund_requested_at if row.refund_review_version == version else None
    return RefundReview(version, REFUND_NOTICE, requested, row.reviewed_at)


@transaction.atomic
def request_refund_review(client: Account, identity: UUID, version: str | None) -> None:
    require_role(client, Role.CLIENT)
    lock_active_client(client.pk)
    eligible = cancelled_paid_workshop_seats().filter(pk=identity, client=client)
    case = eligible.select_for_update(of=("self",)).first()
    if case is None:
        raise NotFoundError
    if case.reviewed_at is not None:
        raise WrongStateError
    if version is None:
        eligible.update(refund_requested_at=None, refund_review_version="")
        return
    if version != WorkshopCheckout.REFUND_REVIEW_VERSION:
        raise OutdatedVersionError
    if case.refund_review_version != version or case.refund_requested_at is None:
        eligible.update(refund_requested_at=timezone.now(), refund_review_version=version)


def _reviewable() -> QuerySet[WorkshopCheckout]:
    return WorkshopCheckout.objects.filter(
        Q(status=CheckoutStatus.REVIEW) | Q(pk__in=workshop_refund_review_cases()),
        verified_at__isnull=False,
    )


def review_queue(admin: Account) -> QuerySet[WorkshopCheckout]:
    require_role(admin, Role.ADMIN)
    return (
        _reviewable()
        .filter(reviewed_at=None)
        .annotate(
            can_reconcile=Exists(live_workshop_reconciliation_cases().filter(pk=OuterRef("pk")))
        )
        .only("id", "verified_at", "gateway_mode", "refund_requested_at")
        .order_by("verified_at", "id")
    )


@transaction.atomic
def reconciliation_reference(admin: Account, identity: UUID) -> Reconciliation:
    require_role(admin, Role.ADMIN)
    eligible = live_workshop_reconciliation_cases().filter(pk=identity)
    owner = eligible.values_list("client_id", flat=True).first()
    if owner is None:
        raise NotFoundError
    client = lock_active_client(owner)
    case = (
        eligible.select_for_update(of=("self",))
        .only("id", "verified_at", "amount_ct", "reference_ct", "refund_requested_at")
        .first()
    )
    if case is None or case.reference_ct is None or case.verified_at is None:
        raise NotFoundError
    grant = authorize(admin, client, Purpose.WORKSHOP_PAYMENT_RECONCILIATION, resource=case.pk)
    amount = unseal(
        grant, client, aad("core_workshopcheckout", "amount", case.pk), bytes(case.amount_ct)
    )
    reference = unseal(
        grant, client, aad("core_workshopcheckout", "reference", case.pk), bytes(case.reference_ct)
    ).decode()
    return Reconciliation(
        case.pk, int(amount), case.verified_at, reference, case.refund_requested_at
    )


@transaction.atomic
def acknowledge(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    case = (
        _reviewable()
        .select_for_update(of=("self",))
        .only("reviewed_at")
        .filter(pk=identity)
        .first()
    )
    if case is None:
        raise NotFoundError
    if case.reviewed_at is None:
        case.reviewed_at = timezone.now()
        case.reviewed_by = admin
        case.save(update_fields=["reviewed_at", "reviewed_by"])
