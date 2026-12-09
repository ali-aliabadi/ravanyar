"""SPEC-0028: consent for a fixed session summary and a named recipient."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, F, Q, QuerySet, When
from django.utils import timezone

from core import notes
from core.access import (
    REFERRAL_VERSION,
    SECOND_OPINION_QUESTION_VERSION,
    SECOND_OPINION_VERSION,
    active_opinion_shares,
    active_referrals,
    authorize,
    seal,
    unseal,
)
from core.booking import SESSION
from core.crypto import aad
from core.errors import (
    AccessDeniedError,
    BadDeadlineError,
    NotFoundError,
    OutdatedVersionError,
    WrongStateError,
)
from core.models import (
    Account,
    Booking,
    BookingStatus,
    Purpose,
    Referral,
    ReferralStatus,
    Review,
    Role,
    TherapistProfile,
)
from core.verification import require_role

DURATION = timedelta(days=14)
OPEN = (ReferralStatus.PROPOSED, ReferralStatus.SHARED)


class Decision(StrEnum):
    ACCEPT = "accept"
    DECLINE = "decline"
    COMPLETE = "complete"


class ListStatus(StrEnum):
    PROPOSED = "proposed"
    SHARED = "shared"
    ACCEPTED = "accepted"
    REVIEWED = "reviewed"
    CLOSED = "closed"
    DECLINED = "declined"


class Direction(StrEnum):
    SENT = "sent"
    RECEIVED = "received"


@dataclass(frozen=True)
class Entry:
    id: UUID
    sender: str
    recipient: str
    appointment_at: datetime
    expires_at: datetime
    status: ReferralStatus
    received: bool
    accepted_at: datetime | None
    review_completed_at: datetime | None


@dataclass(frozen=True)
class Detail:
    entry: Entry
    consent_version: str | None
    summary: str | None = None
    consultation_question: str | None = None
    written_opinion_shared: bool = False
    question_only_version: str | None = None
    alternative_excluded_recipient: UUID | None = None
    unanswered_expiry: bool = False


def _location(item: Referral) -> bytes:
    return aad("core_referral", "snapshot", item.pk)


def _question_location(item: Referral) -> bytes:
    return aad("core_referral", "second_opinion_question", item.pk)


def _consent_version(item: Referral) -> str:
    if item.version == SECOND_OPINION_QUESTION_VERSION:
        return SECOND_OPINION_QUESTION_VERSION
    if item.question_ct is not None or item.version == SECOND_OPINION_VERSION:
        return SECOND_OPINION_VERSION
    return REFERRAL_VERSION


def _approved() -> QuerySet[Account]:
    return Account.objects.filter(
        is_active=True, role=Role.THERAPIST, therapist_profile__status=Review.APPROVED
    )


def _public_name(account: Account) -> str:
    profile: TherapistProfile | None = getattr(account, "therapist_profile", None)
    return (
        profile.display_name
        if profile is not None and account.is_active and profile.status == Review.APPROVED
        else ""
    )


def _metadata(item: Referral, actor: Account) -> Entry:
    status = ReferralStatus(item.status)
    if status in OPEN and item.expires_at <= timezone.now():
        status = ReferralStatus.CLOSED
    return Entry(
        item.pk,
        _public_name(item.booking.slot.therapist),
        _public_name(item.recipient),
        item.booking.slot.start_at,
        item.expires_at,
        status,
        item.recipient_id == actor.pk,
        item.accepted_at,
        item.review_completed_at,
    )


def _related() -> QuerySet[Referral]:
    return Referral.objects.select_related(
        "booking__slot__therapist__therapist_profile", "recipient__therapist_profile"
    )


def _visible(actor: Account) -> QuerySet[Referral]:
    rows = _related().filter(booking__client__is_active=True)
    if actor.role == Role.CLIENT:
        return rows.filter(booking__client=actor)
    if actor.role == Role.THERAPIST:
        return rows.filter(
            Q(booking__slot__therapist=actor) | Q(pk__in=active_referrals(actor).values("pk"))
        )
    raise AccessDeniedError


def page(
    actor: Account,
    number: int,
    status: ListStatus | None = None,
    direction: Direction | None = None,
) -> tuple[list[Entry], int]:
    rows = _visible(actor)
    if direction is not None:
        require_role(actor, Role.THERAPIST)
        if direction == Direction.SENT:
            rows = rows.filter(booking__slot__therapist=actor)
        else:
            rows = rows.filter(pk__in=active_referrals(actor).values("pk"))
    return _page(_by_status(rows, status), actor, number)


def case_page(
    actor: Account, identity: UUID, number: int, status: ListStatus | None = None
) -> tuple[list[Entry], int]:
    owned = _related().filter(booking__client__is_active=True)
    if actor.role == Role.CLIENT:
        owned = owned.filter(booking__client=actor)
    else:
        require_role(actor, Role.THERAPIST)
        owned = owned.filter(
            booking__slot__therapist=actor,
            booking__slot__therapist__is_active=True,
            booking__slot__therapist__therapist_profile__status=Review.APPROVED,
        )
    booking = owned.filter(pk=identity).values_list("booking_id", flat=True).first()
    if booking is None:
        raise NotFoundError
    return _page(_by_status(owned.filter(booking_id=booking), status), actor, number)


def _by_status(rows: QuerySet[Referral], status: ListStatus | None) -> QuerySet[Referral]:
    if status is None:
        return rows
    if status == ListStatus.REVIEWED:
        return rows.filter(review_completed_at__isnull=False)
    now = timezone.now()
    if status == ListStatus.CLOSED:
        expired = Q(status__in=OPEN, expires_at__lte=now)
        return rows.filter(Q(status=ReferralStatus.CLOSED) | expired)
    if status in (ListStatus.SHARED, ListStatus.ACCEPTED):
        return rows.filter(
            status=ReferralStatus.SHARED,
            expires_at__gt=now,
            accepted_at__isnull=status == ListStatus.SHARED,
        )
    if status == ListStatus.PROPOSED:
        return rows.filter(status=ReferralStatus.PROPOSED, expires_at__gt=now)
    return rows.filter(status=ReferralStatus.DECLINED)


def _page(rows: QuerySet[Referral], actor: Account, number: int) -> tuple[list[Entry], int]:
    ordered = rows.defer("snapshot_ct", "question_ct", "opinion_ct", "goals_snapshot_ct").order_by(
        "-created_at", "-id"
    )
    pagination = Paginator(ordered, 20)
    return [_metadata(item, actor) for item in pagination.get_page(number)], pagination.count


def _close(
    rows: QuerySet[Referral],
    at: datetime,
    status: ReferralStatus = ReferralStatus.CLOSED,
    *,
    expiry: bool = False,
) -> int:
    unanswered_at = (
        Case(
            When(status=ReferralStatus.SHARED, accepted_at__isnull=True, then=F("expires_at")),
        )
        if expiry
        else None
    )
    return rows.filter(status__in=OPEN).update(
        status=status,
        snapshot_ct=None,
        question_ct=None,
        closed_at=at,
        unanswered_expired_at=unanswered_at,
        opinion_ct=None,
        opinion_published_at=None,
        opinion_consent_at=None,
        opinion_consent_version="",
        opinion_shared_at=None,
        opinion_share_version="",
        goals_snapshot_ct=None,
        goals_shared_at=None,
        goals_share_version="",
    )


@transaction.atomic
def propose(
    therapist: Account,
    booking_id: UUID,
    recipient_id: UUID,
    consultation_question: str | None = None,
) -> UUID:
    require_role(therapist, Role.THERAPIST)
    booking = (
        Booking.objects.select_related("slot")
        .filter(pk=booking_id, slot__therapist=therapist, client__is_active=True)
        .first()
    )
    if booking is None or recipient_id == therapist.pk:
        raise NotFoundError
    if booking.status != BookingStatus.BOOKED or booking.slot.start_at > timezone.now() - SESSION:
        raise WrongStateError
    locked = {
        account.pk: account
        for account in Account.objects.select_for_update()
        .filter(pk__in=[booking.client_id, therapist.pk, recipient_id], is_active=True)
        .order_by("pk")
    }
    if len(locked) != 3 or _approved().filter(pk__in=[therapist.pk, recipient_id]).count() != 2:
        raise NotFoundError
    now = timezone.now()
    existing = Referral.objects.filter(booking=booking, recipient_id=recipient_id)
    _close(existing.filter(expires_at__lte=now), now, expiry=True)
    if existing.filter(status__in=OPEN).exists():
        raise WrongStateError
    summary = notes.confirmed_for_referral(therapist, booking_id)
    item = Referral(booking=booking, recipient_id=recipient_id, expires_at=now + DURATION)
    owner = locked[booking.client_id]
    item.snapshot_ct = seal(owner, _location(item), summary.encode())
    if consultation_question is not None:
        item.question_ct = seal(owner, _question_location(item), consultation_question.encode())
    item.save(force_insert=True)
    return item.pk


def _unanswered_expiry(item: Referral) -> bool:
    return item.unanswered_expired_at is not None or (
        item.status == ReferralStatus.SHARED
        and item.accepted_at is None
        and item.expires_at <= timezone.now()
    )


def propose_alternative(
    therapist: Account, previous_id: UUID, recipient_id: UUID, consultation_question: str | None
) -> UUID:
    require_role(therapist, Role.THERAPIST)
    previous = (
        Referral.objects.filter(
            pk=previous_id, booking__slot__therapist=therapist, booking__client__is_active=True
        )
        .only(
            "booking_id",
            "recipient_id",
            "status",
            "accepted_at",
            "expires_at",
            "unanswered_expired_at",
        )
        .first()
    )
    if previous is None:
        raise NotFoundError
    eligible = previous.status == ReferralStatus.DECLINED or _unanswered_expiry(previous)
    if not eligible or previous.recipient_id == recipient_id:
        raise WrongStateError
    return propose(therapist, previous.booking_id, recipient_id, consultation_question)


def lock_for_client(client: Account, identity: UUID) -> Referral:
    require_role(client, Role.CLIENT)
    item = (
        Referral.objects.select_for_update(of=("self",))
        .filter(pk=identity, booking__client=client, booking__client__is_active=True)
        .first()
    )
    if item is None:
        raise NotFoundError
    return item


@transaction.atomic
def approve(client: Account, identity: UUID, version: str, days: int = DURATION.days) -> None:
    item = lock_for_client(client, identity)
    question_only = version == SECOND_OPINION_QUESTION_VERSION
    narrower = (
        question_only and item.status == ReferralStatus.PROPOSED and item.question_ct is not None
    )
    if version != _consent_version(item) and not narrower:
        raise OutdatedVersionError
    if not 1 <= days <= DURATION.days:
        raise BadDeadlineError
    now = timezone.now()
    if item.expires_at <= now or not _approved().filter(pk=item.recipient_id).exists():
        raise WrongStateError
    if item.status == ReferralStatus.SHARED and item.version == version:
        return
    if item.status != ReferralStatus.PROPOSED or item.snapshot_ct is None:
        raise WrongStateError
    item.status = ReferralStatus.SHARED
    item.version = version
    item.shared_at = now
    item.expires_at = now + timedelta(days=days)
    if question_only:
        item.snapshot_ct = None
    item.save(update_fields=["status", "version", "shared_at", "expires_at", "snapshot_ct"])


@transaction.atomic
def withdraw(client: Account, identity: UUID) -> None:
    item = lock_for_client(client, identity)
    _close(Referral.objects.filter(pk=item.pk), timezone.now())


@transaction.atomic
def respond(recipient: Account, identity: UUID, decision: Decision) -> None:
    require_role(recipient, Role.THERAPIST)
    item = active_referrals(recipient).select_for_update(of=("self",)).filter(pk=identity).first()
    now = timezone.now()
    if item is None or item.expires_at <= now:
        raise NotFoundError
    if decision == Decision.DECLINE:
        if item.review_completed_at is not None:
            raise WrongStateError
        _close(Referral.objects.filter(pk=item.pk), now, ReferralStatus.DECLINED)
    elif decision == Decision.COMPLETE:
        if item.accepted_at is None:
            raise WrongStateError
        if item.review_completed_at is None:
            item.review_completed_at = now
            item.save(update_fields=["review_completed_at"])
    elif item.accepted_at is None:
        item.accepted_at = now
        item.save(update_fields=["accepted_at"])


@transaction.atomic
def detail(actor: Account, identity: UUID) -> Detail:
    item = (
        _visible(actor)
        .select_for_update(of=("self",))
        .select_related("booking__client")
        .filter(pk=identity)
        .first()
    )
    if item is None:
        raise NotFoundError
    entry = _metadata(item, actor)
    if entry.received and entry.status != ReferralStatus.SHARED:
        raise NotFoundError
    consent_version = _consent_version(item) if actor.role == Role.CLIENT else None
    unanswered = entry.status == ReferralStatus.CLOSED and _unanswered_expiry(item)
    if (
        (entry.status == ReferralStatus.DECLINED or unanswered)
        and actor.role == Role.THERAPIST
        and _approved().filter(pk=actor.pk).exists()
    ):
        return Detail(
            entry,
            None,
            alternative_excluded_recipient=item.recipient_id,
            unanswered_expiry=unanswered,
        )
    if (
        item.snapshot_ct is None and item.question_ct is None
    ) or entry.status == ReferralStatus.CLOSED:
        return Detail(entry, consent_version)
    owner = item.booking.client
    if not entry.received and actor.pk != owner.pk:
        return Detail(
            entry,
            consent_version,
            written_opinion_shared=active_opinion_shares(actor).filter(pk=item.pk).exists(),
        )
    grant = authorize(actor, owner, Purpose.REFERRAL, resource=item.pk)
    summary = (
        unseal(grant, owner, _location(item), bytes(item.snapshot_ct)).decode()
        if item.snapshot_ct is not None
        else None
    )
    question = (
        unseal(grant, owner, _question_location(item), bytes(item.question_ct)).decode()
        if item.question_ct is not None
        else None
    )
    question_only_version = (
        SECOND_OPINION_QUESTION_VERSION
        if consent_version is not None and entry.status == ReferralStatus.PROPOSED and question
        else None
    )
    return Detail(
        entry, consent_version, summary, question, question_only_version=question_only_version
    )


def expire() -> int:
    now = timezone.now()
    return _close(Referral.objects.filter(expires_at__lte=now), now, expiry=True)


def forget(account: Account) -> None:
    Referral.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account) | Q(recipient=account)
    ).delete()
