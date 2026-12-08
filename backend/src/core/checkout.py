"""SPEC-0017: reserve a slot and confirm it only after ZarinPal verifies payment."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from core import booking, zarinpal
from core.access import authorize, live_reconciliation_cases, seal, unseal
from core.crypto import aad, blind_index
from core.errors import (
    NotFoundError,
    PaymentAmountChangedError,
    PaymentUnavailableError,
    WrongStateError,
)
from core.models import (
    Account,
    Booking,
    BookingStatus,
    Checkout,
    CheckoutStatus,
    Purpose,
    Review,
    Role,
)
from core.verification import require_role

HOLD = timedelta(minutes=10)


@dataclass(frozen=True)
class Reconciliation:
    id: UUID
    amount: int
    verified_at: datetime
    reference: str


def _read_gateway_value(intent: Checkout, field: str, encrypted: bytes) -> str:
    owner = intent.client
    grant = authorize(owner, owner, Purpose.BOOKING)
    return unseal(grant, owner, aad("core_checkout", field, intent.pk), encrypted).decode()


def _active_client(client_id: UUID) -> Account:
    owner = Account.objects.select_for_update().filter(pk=client_id, is_active=True).first()
    if owner is None:
        raise NotFoundError
    return owner


@transaction.atomic
def _reserve(
    client: Account, slot_id: UUID, mode: zarinpal.Mode, expected_amount: int | None
) -> tuple[Checkout, bool]:
    slot = booking.lock_slot(slot_id)
    if slot is None:
        raise NotFoundError
    owner = _active_client(client.pk)
    existing = booking.active_checkouts().filter(slot=slot).first()
    if existing is not None:
        if (
            existing.client_id != owner.pk
            or existing.authority_ct is None
            or existing.gateway_mode != mode
            or existing.gateway_account_index != _gateway_account(mode)
        ):
            raise WrongStateError
        _check_price(mode, expected_amount, existing.amount)
        existing.client = owner
        return existing, False
    if not booking.is_bookable(slot):
        raise WrongStateError
    amount = slot.therapist.therapist_profile.fee_rial
    if amount is None or amount < zarinpal.MIN_AMOUNT:
        raise WrongStateError
    _check_price(mode, expected_amount, amount)
    return Checkout.objects.create(
        client=owner,
        slot=slot,
        amount=amount,
        expires_at=timezone.now() + HOLD,
        gateway_mode=mode,
        gateway_account_index=_gateway_account(mode),
    ), True


def _check_price(mode: zarinpal.Mode, expected_amount: int | None, amount: int) -> None:
    if mode == zarinpal.Mode.LIVE and expected_amount != amount:
        raise PaymentAmountChangedError


def _gateway_account(mode: zarinpal.Mode) -> str:
    if mode == zarinpal.Mode.LIVE:
        return blind_index(f"zarinpal-live:merchant:{settings.ZARINPAL_LIVE_MERCHANT_ID}")
    return ""


@transaction.atomic
def _store_authority(intent: Checkout, authority: str) -> None:
    owner = _active_client(intent.client_id)
    intent.authority_ct = seal(
        owner, aad("core_checkout", "authority", intent.pk), authority.encode()
    )
    intent.authority_index = blind_index(f"zarinpal-{intent.gateway_mode}:authority:{authority}")
    intent.save(update_fields=["authority_ct", "authority_index"])


def start(
    client: Account, slot_id: UUID, expected_amount: int | None = None
) -> tuple[Checkout, str]:
    require_role(client, Role.CLIENT)
    mode = zarinpal.appointment_mode()
    if mode is None:
        raise WrongStateError
    pending, new = _reserve(client, slot_id, mode, expected_amount)
    if not new:
        assert pending.authority_ct is not None
        return pending, _read_gateway_value(pending, "authority", bytes(pending.authority_ct))
    return_url = (
        settings.ZARINPAL_LIVE_RETURN_URL
        if mode == zarinpal.Mode.LIVE
        else settings.ZARINPAL_RETURN_URL
    )
    callback = f"{return_url}?{urlencode({'checkout': pending.pk})}"
    try:
        authority = zarinpal.request_payment(pending.amount, callback, mode=mode)
    except PaymentUnavailableError:
        Checkout.objects.filter(pk=pending.pk).update(status=CheckoutStatus.FAILED)
        raise
    _store_authority(pending, authority)
    return pending, authority


@transaction.atomic
def _finalize(pending: Checkout, reference: str) -> Checkout:
    slot = booking.lock_slot(pending.slot_id)
    if slot is None:
        raise NotFoundError
    owner = _active_client(pending.client_id)
    current = Checkout.objects.select_for_update().get(pk=pending.pk)
    current.client = owner
    if current.status != CheckoutStatus.PENDING:
        return current
    now = timezone.now()
    available = (
        current.expires_at > now
        and slot.start_at > now
        and slot.withdrawn_at is None
        and slot.therapist.is_active
        and slot.therapist.therapist_profile.status == Review.APPROVED
        and not slot.bookings.filter(status=BookingStatus.BOOKED).exists()
    )
    current.reference_ct = seal(
        owner, aad("core_checkout", "reference", current.pk), reference.encode()
    )
    current.reference_index = blind_index(f"zarinpal-{current.gateway_mode}:reference:{reference}")
    current.verified_at = now
    current.status = CheckoutStatus.REVIEW
    if available:
        current.booking = Booking.objects.create(slot=slot, client=current.client)
        current.status = CheckoutStatus.BOOKED
    current.save(
        update_fields=["reference_ct", "reference_index", "status", "booking", "verified_at"]
    )
    return current


def verify(client: Account, checkout_id: UUID) -> tuple[Checkout, str | None]:
    require_role(client, Role.CLIENT)
    if not (zarinpal.enabled() or zarinpal.live_enabled()):
        raise WrongStateError
    pending = (
        Checkout.objects.select_related("client")
        .filter(pk=checkout_id, client=client, client__is_active=True)
        .first()
    )
    if pending is None:
        raise NotFoundError
    if pending.status == CheckoutStatus.PENDING and pending.authority_ct is not None:
        mode = zarinpal.Mode(pending.gateway_mode)
        if mode == zarinpal.Mode.LIVE:
            if not zarinpal.live_enabled() or pending.gateway_account_index != _gateway_account(
                mode
            ):
                raise PaymentUnavailableError
        elif not zarinpal.enabled():
            raise PaymentUnavailableError
        authority = _read_gateway_value(pending, "authority", bytes(pending.authority_ct))
        reference = zarinpal.verify_payment(pending.amount, authority, mode=mode)
        if reference is not None:
            pending = _finalize(pending, reference)
    if pending.reference_ct is None:
        return pending, None
    return pending, _read_gateway_value(pending, "reference", bytes(pending.reference_ct))


def pending_checkouts(client: Account) -> QuerySet[Checkout]:
    require_role(client, Role.CLIENT)
    return (
        Checkout.objects.filter(
            client=client,
            client__is_active=True,
            status=CheckoutStatus.PENDING,
            authority_ct__isnull=False,
        )
        .only("id", "amount", "created_at", "expires_at", "gateway_mode")
        .order_by("-created_at", "-id")
    )


def _receipts(client: Account) -> QuerySet[Checkout]:
    require_role(client, Role.CLIENT)
    return Checkout.objects.filter(
        client=client,
        client__is_active=True,
        status__in=[CheckoutStatus.BOOKED, CheckoutStatus.REVIEW],
        reference_ct__isnull=False,
    )


def receipts(client: Account) -> QuerySet[Checkout]:
    return _receipts(client).defer("authority_ct", "reference_ct").order_by("-created_at", "-id")


def has_receipts(client: Account, mode: zarinpal.Mode) -> bool:
    return client.role == Role.CLIENT and _receipts(client).filter(gateway_mode=mode).exists()


def receipt(client: Account, checkout_id: UUID) -> tuple[Checkout, str]:
    record = (
        _receipts(client)
        .select_related("client", "booking__slot")
        .defer("authority_ct")
        .filter(pk=checkout_id)
        .first()
    )
    if record is None or record.reference_ct is None:
        raise NotFoundError
    return record, _read_gateway_value(record, "reference", bytes(record.reference_ct))


def _unmatched() -> QuerySet[Checkout]:
    return Checkout.objects.filter(
        status=CheckoutStatus.REVIEW,
        booking__isnull=True,
        reference_ct__isnull=False,
        verified_at__isnull=False,
    )


def review_queue(admin: Account) -> QuerySet[Checkout]:
    require_role(admin, Role.ADMIN)
    return (
        _unmatched()
        .filter(reviewed_at=None)
        .annotate(can_reconcile=Exists(live_reconciliation_cases().filter(pk=OuterRef("pk"))))
        .only("id", "amount", "verified_at", "gateway_mode")
        .order_by("verified_at", "id")
    )


def reconciliation_reference(admin: Account, identity: UUID) -> Reconciliation:
    require_role(admin, Role.ADMIN)
    case = (
        live_reconciliation_cases()
        .select_related("client")
        .defer("authority_ct")
        .filter(pk=identity)
        .first()
    )
    if case is None or case.reference_ct is None or case.verified_at is None:
        raise NotFoundError
    grant = authorize(admin, case.client, Purpose.PAYMENT_RECONCILIATION, resource=case.pk)
    location = aad("core_checkout", "reference", case.pk)
    reference = unseal(grant, case.client, location, bytes(case.reference_ct)).decode()
    return Reconciliation(case.pk, case.amount, case.verified_at, reference)


def acknowledge(admin: Account, checkout_id: UUID) -> None:
    require_role(admin, Role.ADMIN)
    matching = _unmatched().filter(pk=checkout_id)
    written = matching.filter(reviewed_at=None).update(
        reviewed_at=timezone.now(), reviewed_by=admin
    )
    if not written and not matching.exists():
        raise NotFoundError
