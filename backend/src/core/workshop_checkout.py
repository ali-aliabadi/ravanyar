"""Seat holds and private receipts for workshop checkout."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import workshop_payment_reviews, workshop_registration, workshops, zarinpal
from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import (
    NotFoundError,
    OutdatedVersionError,
    PaymentUnavailableError,
    WorkshopFullError,
    WrongStateError,
)
from core.models import Account, CheckoutStatus, Purpose, Role, Workshop, WorkshopCheckout
from core.verification import require_role

HOLD = timedelta(minutes=10)


@dataclass(frozen=True)
class Quote:
    workshop_id: UUID
    publication: datetime
    amount: int
    version: str


@dataclass(frozen=True)
class Receipt:
    id: UUID
    status: CheckoutStatus
    amount: int
    reference: str | None
    expires_at: datetime
    reviewed_at: datetime | None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    seat_cancelled_at: datetime | None = None
    refund_review: workshop_payment_reviews.RefundReview | None = None
    demo: bool = False


def _active_buyer(identity: UUID) -> Account:
    buyer = Account.objects.select_for_update().filter(pk=identity, is_active=True).first()
    if buyer is None:
        raise NotFoundError
    return buyer


def _published_workshop(identity: UUID | None) -> Workshop | None:
    if identity is None:
        return None
    return workshops.available().select_for_update(of=("self",)).filter(pk=identity).first()


def _read(row: WorkshopCheckout, field: str, ciphertext: bytes) -> str:
    owner = row.client
    grant = authorize(owner, owner, Purpose.WORKSHOP_CHECKOUT)
    return unseal(grant, owner, aad("core_workshopcheckout", field, row.pk), ciphertext).decode()


def _seal(row: WorkshopCheckout, field: str, value: str) -> bytes:
    return seal(row.client, aad("core_workshopcheckout", field, row.pk), value.encode())


def _quoted_workshop(quote: Quote) -> tuple[Workshop, datetime]:
    workshop = _published_workshop(quote.workshop_id)
    now = timezone.now()
    if (
        workshop is None
        or workshop.start_at <= now
        or workshop.published_at != quote.publication
        or workshop.price_rial != quote.amount
    ):
        raise WrongStateError
    if quote.version != workshop_registration.PARTICIPATION_VERSION:
        raise OutdatedVersionError
    return workshop, now


@transaction.atomic
def _hold(client: Account, quote: Quote, mode: zarinpal.Mode) -> tuple[WorkshopCheckout, bool]:
    buyer = _active_buyer(client.pk)
    workshop, now = _quoted_workshop(quote)
    seats = workshop.registrations.filter(cancelled_at=None)
    if seats.filter(client=buyer).exists():
        raise WrongStateError
    holds = workshops.checkout_holds(now).filter(workshop=workshop)
    hold = holds.filter(client=buyer).first()
    gateway_account = zarinpal.account_fingerprint(mode)
    if hold is not None:
        if (
            hold.authority_ct is None
            or hold.gateway_mode != mode
            or hold.gateway_account_index != gateway_account
            or hold.participation_version != quote.version
        ):
            raise WrongStateError
        hold.client = buyer
        if _amount(hold) != quote.amount:
            raise WrongStateError
        return hold, False
    if seats.count() + holds.count() >= workshop.capacity:
        raise WorkshopFullError
    row = WorkshopCheckout(
        client=buyer,
        workshop=workshop,
        publication=quote.publication,
        participation_version=quote.version,
        participation_at=now,
        expires_at=min(now + HOLD, workshop.start_at),
        gateway_mode=mode,
        gateway_account_index=gateway_account,
    )
    row.amount_ct = _seal(row, "amount", str(quote.amount))
    row.save(force_insert=True)
    return row, True


@transaction.atomic
def _store_authority(row: WorkshopCheckout, authority: str) -> None:
    owner = _active_buyer(row.client_id)
    workshop = _published_workshop(row.workshop_id)
    now = timezone.now()
    if workshop is None or workshop.published_at != row.publication or row.expires_at <= now:
        raise WrongStateError
    row.client = owner
    row.authority_ct = _seal(row, "authority", authority)
    row.save(update_fields=["authority_ct"])


def start(client: Account, quote: Quote) -> tuple[WorkshopCheckout, str]:
    require_role(client, Role.CLIENT)
    mode = zarinpal.workshop_mode()
    if mode is None:
        raise WrongStateError
    row, created = _hold(client, quote, mode)
    if not created:
        assert row.authority_ct is not None
        return row, _read(row, "authority", bytes(row.authority_ct))
    callback = zarinpal.return_url(mode, "workshop_checkout", row.pk)
    try:
        authority = zarinpal.request_payment(quote.amount, callback, mode=mode)
    except PaymentUnavailableError:
        WorkshopCheckout.objects.filter(pk=row.pk).update(status=CheckoutStatus.FAILED)
        raise
    _store_authority(row, authority)
    return row, authority


@transaction.atomic
def demonstrate(client: Account, quote: Quote) -> Receipt:
    require_role(client, Role.CLIENT)
    buyer = _active_buyer(client.pk)
    if not workshops.demo_checkout_available(buyer):
        raise WrongStateError
    workshop, now = _quoted_workshop(quote)
    seat = workshop.registrations.filter(client=buyer).first()
    if seat is not None and seat.cancelled_at is None:
        if seat.participation_at is None:
            raise WrongStateError
        current = WorkshopCheckout.objects.filter(
            client=buyer,
            workshop=workshop,
            demo=True,
            publication=quote.publication,
            participation_at=seat.participation_at,
            seat_cancelled_at=None,
        ).first()
        if current is None or _amount(current) != quote.amount:
            raise WrongStateError
        return _receipt(current, quote.amount)

    seats = workshop.registrations.filter(cancelled_at=None)
    holds = workshops.checkout_holds(now).filter(workshop=workshop)
    if seats.count() + holds.count() >= workshop.capacity or holds.filter(client=buyer).exists():
        raise WrongStateError
    row = WorkshopCheckout(
        client=buyer,
        workshop=workshop,
        publication=quote.publication,
        participation_version=quote.version,
        participation_at=now,
        expires_at=min(now + HOLD, workshop.start_at),
        demo=True,
        status=CheckoutStatus.BOOKED,
        verified_at=now,
    )
    row.amount_ct = _seal(row, "amount", str(quote.amount))
    row.save(force_insert=True)
    workshop_registration.confirm_locked(workshop, buyer, seat, now, quote.version)
    return _receipt(row, quote.amount)


def history(client: Account) -> QuerySet[WorkshopCheckout]:
    require_role(client, Role.CLIENT)
    return WorkshopCheckout.objects.filter(client=client, client__is_active=True).order_by(
        "-created_at", "-id"
    )


def _own(client: Account, identity: UUID) -> WorkshopCheckout:
    row = history(client).select_related("client").filter(pk=identity).first()
    if row is None:
        raise NotFoundError
    return row


@transaction.atomic
def _finalize(row: WorkshopCheckout, amount: int, reference: str) -> WorkshopCheckout:
    owner = _active_buyer(row.client_id)
    workshop = _published_workshop(row.workshop_id)
    current = WorkshopCheckout.objects.select_for_update().get(pk=row.pk)
    current.client = owner
    if current.status != CheckoutStatus.PENDING:
        return current
    current.reference_ct = _seal(current, "reference", reference)
    current.reference_index = blind_index(f"workshop-{current.gateway_mode}:reference:{reference}")
    current.verified_at = timezone.now()
    current.status = CheckoutStatus.REVIEW
    if (
        workshop is not None
        and workshop.published_at == current.publication
        and workshop.price_rial == amount
        and current.expires_at > current.verified_at
        and workshop.registrations.filter(cancelled_at=None).count() < workshop.capacity
    ):
        seat = workshop.registrations.filter(client=owner).first()
        if seat is None or seat.cancelled_at is not None:
            workshop_registration.confirm_locked(
                workshop, owner, seat, current.participation_at, current.participation_version
            )
            current.status = CheckoutStatus.BOOKED
    current.save(update_fields=["reference_ct", "reference_index", "status", "verified_at"])
    return current


def _amount(row: WorkshopCheckout) -> int:
    return int(_read(row, "amount", bytes(row.amount_ct)))


def _receipt(row: WorkshopCheckout, amount: int) -> Receipt:
    reference = (
        _read(row, "reference", bytes(row.reference_ct)) if row.reference_ct is not None else None
    )
    return Receipt(
        row.pk,
        CheckoutStatus(row.status),
        amount,
        reference,
        row.expires_at,
        row.reviewed_at,
        zarinpal.Mode(row.gateway_mode),
        row.seat_cancelled_at,
        workshop_payment_reviews.refund_review(row),
        row.demo,
    )


def receipt(client: Account, identity: UUID) -> Receipt:
    row = _own(client, identity)
    return _receipt(row, _amount(row))


def verify(client: Account, identity: UUID) -> Receipt:
    row = _own(client, identity)
    if not (zarinpal.enabled() or zarinpal.live_enabled()):
        raise WrongStateError
    amount = _amount(row)
    if row.status == CheckoutStatus.PENDING and row.authority_ct is not None:
        mode = zarinpal.Mode(row.gateway_mode)
        if not zarinpal.can_verify(mode, row.gateway_account_index):
            raise PaymentUnavailableError
        authority = _read(row, "authority", bytes(row.authority_ct))
        reference = zarinpal.verify_payment(amount, authority, mode=mode)
        if reference is not None:
            row = _finalize(row, amount, reference)
    return _receipt(row, amount)
