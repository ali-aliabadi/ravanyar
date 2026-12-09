"""Purchases scoped to one buyer and one reviewed pack edition."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import F, QuerySet
from django.utils import timezone

from core import learning_pack_gateway, zarinpal
from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import (
    NotFoundError,
    PaymentAmountChangedError,
    PaymentUnavailableError,
    WrongStateError,
)
from core.models import (
    Account,
    LearningPack,
    LearningPackEdition,
    LearningPackPurchase,
    PackPurchaseStatus,
    Purpose,
    Role,
)
from core.verification import require_role

HOLD = timedelta(minutes=10)


@dataclass(frozen=True)
class Offer:
    pack_id: UUID
    edition: int
    amount: int
    days: int


@dataclass(frozen=True)
class Receipt:
    id: UUID
    status: PackPurchaseStatus
    amount: int
    edition: int
    reference: str | None
    access_until: datetime | None
    reviewed_at: datetime | None
    can_resume: bool = False
    completed_at: datetime | None = None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    demo: bool = False


@dataclass(frozen=True)
class Lesson:
    title: str
    text: str
    edition: int
    completed_at: datetime | None = None
    worksheet_text: str | None = None
    audio_id: str | None = None
    video_id: str | None = None
    worksheet_download_allowed: bool = False
    arts_topic: str | None = None
    source_id: str | None = None
    anonymous_feedback_available: bool = False


def _location(row: LearningPackPurchase, field: str) -> bytes:
    return aad("core_learningpackpurchase", field, row.pk)


def _read(row: LearningPackPurchase, field: str, ciphertext: bytes) -> str:
    owner = row.client
    grant = authorize(owner, owner, Purpose.LEARNING_PURCHASE)
    return unseal(grant, owner, _location(row, field), ciphertext).decode()


def _offer(row: LearningPackPurchase) -> Offer:
    data = json.loads(_read(row, "offer", bytes(row.offer_ct)))
    return Offer(UUID(data["pack"]), data["edition"], data["amount"], data["days"])


def _current_offer(pack_id: UUID, number: int, *, lock: bool = True) -> Offer | None:
    current = LearningPack.objects.filter(pk=pack_id, published_at__isnull=False, edition=number)
    if lock:
        current = current.select_for_update()
    if not current.exists():
        return None
    edition = (
        LearningPackEdition.objects.filter(pack_id=pack_id, number=number)
        .exclude(lesson_snapshot="")
        .only("price_rial", "paid_access_days")
        .first()
    )
    if edition is None or edition.price_rial is None or edition.paid_access_days is None:
        return None
    return Offer(pack_id, number, edition.price_rial, edition.paid_access_days)


def _active_owner(identity: UUID) -> Account:
    owner = Account.objects.select_for_update().filter(pk=identity, is_active=True).first()
    if owner is None:
        raise NotFoundError
    return owner


@transaction.atomic
def _reserve(
    client: Account,
    pack_id: UUID,
    number: int,
    mode: zarinpal.Mode,
    expected_amount: int | None,
    *,
    demo: bool = False,
) -> tuple[LearningPackPurchase, Offer, bool]:
    owner = _active_owner(client.pk)
    if demo and not learning_pack_gateway.demo_available(owner):
        raise WrongStateError
    offer = _current_offer(pack_id, number)
    if offer is None:
        raise WrongStateError
    if (
        mode == zarinpal.Mode.LIVE or expected_amount is not None
    ) and offer.amount != expected_amount:
        raise PaymentAmountChangedError
    index = blind_index(f"learning-pack-purchase:{owner.pk}:{pack_id}:{number}")
    attempts = LearningPackPurchase.objects.filter(client=owner, offer_index=index, demo=demo)
    now = timezone.now()
    granted = attempts.filter(status=PackPurchaseStatus.GRANTED, access_until__gt=now).first()
    if granted is not None:
        if demo:
            return granted, _offer(granted), False
        raise WrongStateError
    existing = attempts.filter(status=PackPurchaseStatus.PENDING, expires_at__gt=now).first()
    gateway_account = zarinpal.account_fingerprint(mode)
    if existing is not None:
        existing.client = owner
        if (
            existing.authority_ct is None
            or existing.gateway_mode != mode
            or existing.gateway_account_index != gateway_account
            or _offer(existing) != offer
        ):
            raise WrongStateError
        return existing, offer, False
    row = LearningPackPurchase(
        client=owner,
        offer_index=index,
        expires_at=now + HOLD,
        gateway_mode=mode,
        gateway_account_index=gateway_account,
    )
    if demo:
        row.demo = True
        row.status = PackPurchaseStatus.GRANTED
        row.verified_at = now
        row.access_until = now + timedelta(days=offer.days)
    quote = {"pack": str(pack_id), "edition": number, "amount": offer.amount, "days": offer.days}
    row.offer_ct = seal(owner, _location(row, "offer"), json.dumps(quote).encode())
    row.save(force_insert=True)
    if demo:
        LearningPack.objects.filter(pk=pack_id).update(
            demo_activation_count=F("demo_activation_count") + 1,
            demo_activation_subtotal_rial=F("demo_activation_subtotal_rial") + offer.amount,
        )
    return row, offer, True


@transaction.atomic
def _save_authority(row: LearningPackPurchase, authority: str) -> None:
    owner = _active_owner(row.client_id)
    row.authority_ct = seal(owner, _location(row, "authority"), authority.encode())
    row.authority_index = blind_index(f"learning-{row.gateway_mode}:authority:{authority}")
    row.save(update_fields=["authority_ct", "authority_index"])


def start(
    client: Account, pack_id: UUID, number: int, expected_amount: int | None = None
) -> learning_pack_gateway.Started:
    require_role(client, Role.CLIENT)
    mode = zarinpal.learning_pack_mode()
    if mode is None:
        raise WrongStateError
    row, offer, created = _reserve(client, pack_id, number, mode, expected_amount)
    if not created:
        assert row.authority_ct is not None
        authority = _read(row, "authority", bytes(row.authority_ct))
        return learning_pack_gateway.payment(row, offer.amount, authority)
    try:
        authority = learning_pack_gateway.request_authority(row, offer.amount)
    except PaymentUnavailableError:
        LearningPackPurchase.objects.filter(pk=row.pk).update(status=PackPurchaseStatus.FAILED)
        raise
    _save_authority(row, authority)
    return learning_pack_gateway.payment(row, offer.amount, authority)


def history(client: Account) -> QuerySet[LearningPackPurchase]:
    require_role(client, Role.CLIENT)
    return LearningPackPurchase.objects.filter(client=client, client__is_active=True).order_by(
        "-created_at", "-id"
    )


def owned_purchase(client: Account, identity: UUID, *, lock: bool = False) -> LearningPackPurchase:
    matching = history(client).select_related("client").filter(pk=identity)
    row = (matching.select_for_update(of=("self",)) if lock else matching).first()
    if row is None:
        raise NotFoundError
    return row


def _resumable(row: LearningPackPurchase) -> bool:
    return (
        row.gateway_mode == zarinpal.learning_pack_mode()
        and learning_pack_gateway.can_verify(row)
        and row.status == PackPurchaseStatus.PENDING
        and row.authority_ct is not None
        and row.expires_at > timezone.now()
    )


@transaction.atomic
def resume(client: Account, identity: UUID) -> learning_pack_gateway.Started:
    require_role(client, Role.CLIENT)
    _active_owner(client.pk)
    row = owned_purchase(client, identity, lock=True)
    if not _resumable(row) or row.authority_ct is None:
        raise WrongStateError
    offer = _offer(row)
    if _current_offer(offer.pack_id, offer.edition) != offer:
        raise WrongStateError
    authority = _read(row, "authority", bytes(row.authority_ct))
    return learning_pack_gateway.payment(row, offer.amount, authority)


@transaction.atomic
def _finalize(row: LearningPackPurchase, offer: Offer, reference: str) -> LearningPackPurchase:
    owner = _active_owner(row.client_id)
    current = LearningPackPurchase.objects.select_for_update().get(pk=row.pk)
    current.client = owner
    if current.status != PackPurchaseStatus.PENDING:
        return current
    now = timezone.now()
    current.reference_ct = seal(owner, _location(current, "reference"), reference.encode())
    current.reference_index = blind_index(f"learning-{current.gateway_mode}:reference:{reference}")
    current.verified_at = now
    current.status = PackPurchaseStatus.REVIEW
    if current.expires_at > now and _current_offer(offer.pack_id, offer.edition) == offer:
        current.access_until = now + timedelta(days=offer.days)
        current.status = PackPurchaseStatus.GRANTED
    current.save(
        update_fields=["reference_ct", "reference_index", "verified_at", "status", "access_until"]
    )
    return current


def _receipt(row: LearningPackPurchase, offer: Offer) -> Receipt:
    reference = (
        _read(row, "reference", bytes(row.reference_ct)) if row.reference_ct is not None else None
    )
    access_until = row.access_until
    if row.demo and not learning_pack_gateway.demo_account(row.client):
        access_until = None
    return Receipt(
        row.pk,
        PackPurchaseStatus(row.status),
        offer.amount,
        offer.edition,
        reference,
        access_until,
        row.reviewed_at,
        _resumable(row) and _current_offer(offer.pack_id, offer.edition, lock=False) == offer,
        row.completed_at,
        zarinpal.Mode(row.gateway_mode),
        row.demo,
    )


def receipt(client: Account, identity: UUID) -> Receipt:
    row = owned_purchase(client, identity)
    return _receipt(row, _offer(row))


def demonstrate(client: Account, pack_id: UUID, number: int, expected_amount: int) -> Receipt:
    require_role(client, Role.CLIENT)
    row, offer, _ = _reserve(
        client, pack_id, number, zarinpal.Mode.SANDBOX, expected_amount, demo=True
    )
    return _receipt(row, offer)


def verify(client: Account, identity: UUID) -> Receipt:
    row = owned_purchase(client, identity)
    if not (zarinpal.enabled() or zarinpal.live_enabled()):
        raise WrongStateError
    offer = _offer(row)
    if row.status == PackPurchaseStatus.PENDING and row.authority_ct is not None:
        if not learning_pack_gateway.can_verify(row):
            raise PaymentUnavailableError
        authority = _read(row, "authority", bytes(row.authority_ct))
        reference = zarinpal.verify_payment(
            offer.amount, authority, mode=zarinpal.Mode(row.gateway_mode)
        )
        if reference is not None:
            row = _finalize(row, offer, reference)
    return _receipt(row, offer)


def can_access_lesson(row: LearningPackPurchase) -> bool:
    return (
        row.status == PackPurchaseStatus.GRANTED
        and row.access_until is not None
        and row.access_until > timezone.now()
        and (not row.demo or learning_pack_gateway.demo_account(row.client))
    )


def completed_test_offer(client: Account, identity: UUID, *, lock: bool) -> Offer:
    row = owned_purchase(client, identity, lock=lock)
    if not row.demo or row.completed_at is None or not can_access_lesson(row):
        raise NotFoundError
    return _offer(row)


def lesson(client: Account, identity: UUID) -> Lesson:
    row = owned_purchase(client, identity)
    if not can_access_lesson(row):
        raise NotFoundError
    offer = _offer(row)
    edition = (
        LearningPackEdition.objects.filter(pack_id=offer.pack_id, number=offer.edition)
        .select_related("pack")
        .only(
            "lesson_title",
            "lesson_snapshot",
            "worksheet_snapshot",
            "audio_id",
            "video_id",
            "worksheet_download_allowed",
            "arts_topic",
            "source_id",
            "pack__published_at",
            "pack__edition",
        )
        .first()
    )
    if edition is None or not edition.lesson_snapshot:
        raise NotFoundError
    return Lesson(
        edition.lesson_title,
        edition.lesson_snapshot,
        offer.edition,
        row.completed_at,
        edition.worksheet_snapshot or None,
        edition.audio_id or None,
        edition.video_id or None,
        edition.worksheet_download_allowed and bool(edition.worksheet_snapshot),
        edition.arts_topic or None,
        edition.source_id or None,
        anonymous_feedback_available=(
            row.demo
            and edition.pack.published_at is not None
            and edition.pack.edition == offer.edition
        ),
    )
