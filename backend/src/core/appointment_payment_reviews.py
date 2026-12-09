"""Consented refund requests and audited appointment payment reviews."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from core import zarinpal
from core.access import (
    authorize,
    cancelled_paid_appointments,
    live_reconciliation_cases,
    refund_review_cases,
    unseal,
)
from core.checkout import lock_active_client
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, BookingStatus, Checkout, CheckoutStatus, Purpose, Role
from core.verification import require_role

REFUND_NOTICE = (
    "با ثبت درخواست، مبلغ، زمان پرداخت و شمارهٔ پیگیری را با پشتیبانی پرداخت روان‌یار "
    "به‌اشتراک می‌گذارید. این درخواست برای بررسی است. می‌توانید تا پیش از تکمیل بررسی آن را پس بگیرید."
)


@dataclass(frozen=True)
class Reconciliation:
    id: UUID
    amount: int
    verified_at: datetime
    reference: str
    refund_requested_at: datetime | None = None


@dataclass(frozen=True)
class RefundReview:
    version: str
    notice: str
    requested_at: datetime | None
    reviewed_at: datetime | None


def refund_review(record: Checkout) -> RefundReview | None:
    if (
        record.gateway_mode != zarinpal.Mode.LIVE
        or record.verified_at is None
        or record.status != CheckoutStatus.BOOKED
        or record.booking is None
        or record.booking.status != BookingStatus.CANCELLED
    ):
        return None
    if (
        record.refund_review_version != Checkout.REFUND_REVIEW_VERSION
        and record.reviewed_at is None
    ):
        return RefundReview(Checkout.REFUND_REVIEW_VERSION, REFUND_NOTICE, None, None)
    return RefundReview(
        Checkout.REFUND_REVIEW_VERSION,
        REFUND_NOTICE,
        record.refund_requested_at,
        record.reviewed_at,
    )


@transaction.atomic
def request_refund_review(client: Account, identity: UUID, version: str | None) -> None:
    require_role(client, Role.CLIENT)
    lock_active_client(client.pk)
    matching = cancelled_paid_appointments().filter(pk=identity, client=client)
    case = matching.select_for_update(of=("self",)).first()
    if case is None:
        raise NotFoundError
    if case.reviewed_at is not None:
        raise WrongStateError
    if version is None:
        matching.update(refund_requested_at=None, refund_review_version="")
        return
    if version != Checkout.REFUND_REVIEW_VERSION:
        raise OutdatedVersionError
    if case.refund_review_version != version or case.refund_requested_at is None:
        matching.update(refund_requested_at=timezone.now(), refund_review_version=version)


def forget(client: Account) -> None:
    Checkout.objects.filter(client=client, refund_requested_at__isnull=False).update(
        refund_requested_at=None, refund_review_version=""
    )


def _reviewable() -> QuerySet[Checkout]:
    return Checkout.objects.filter(
        Q(status=CheckoutStatus.REVIEW, booking__isnull=True) | Q(pk__in=refund_review_cases()),
        reference_ct__isnull=False,
        verified_at__isnull=False,
    )


def review_queue(admin: Account) -> QuerySet[Checkout]:
    require_role(admin, Role.ADMIN)
    return (
        _reviewable()
        .filter(reviewed_at=None)
        .annotate(can_reconcile=Exists(live_reconciliation_cases().filter(pk=OuterRef("pk"))))
        .only("id", "amount", "verified_at", "gateway_mode", "refund_requested_at")
        .order_by("verified_at", "id")
    )


@transaction.atomic
def reconciliation_reference(admin: Account, identity: UUID) -> Reconciliation:
    require_role(admin, Role.ADMIN)
    eligible = live_reconciliation_cases().filter(pk=identity)
    owner = eligible.values_list("client_id", flat=True).first()
    if owner is None:
        raise NotFoundError
    lock_active_client(owner)
    case = (
        eligible.select_for_update(of=("self",))
        .select_related("client")
        .defer("authority_ct")
        .first()
    )
    if case is None or case.reference_ct is None or case.verified_at is None:
        raise NotFoundError
    grant = authorize(admin, case.client, Purpose.PAYMENT_RECONCILIATION, resource=case.pk)
    location = aad("core_checkout", "reference", case.pk)
    reference = unseal(grant, case.client, location, bytes(case.reference_ct)).decode()
    return Reconciliation(
        case.pk, case.amount, case.verified_at, reference, case.refund_requested_at
    )


@transaction.atomic
def acknowledge(admin: Account, checkout_id: UUID) -> None:
    require_role(admin, Role.ADMIN)
    case = Checkout.objects.select_for_update().only("reviewed_at").filter(pk=checkout_id).first()
    if case is None or not _reviewable().filter(pk=checkout_id).exists():
        raise NotFoundError
    if case.reviewed_at is None:
        case.reviewed_at = timezone.now()
        case.reviewed_by = admin
        case.save(update_fields=["reviewed_at", "reviewed_by"])
