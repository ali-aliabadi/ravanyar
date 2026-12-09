"""Private experience ratings for a client's finished bookings."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import booking
from core.access import (
    SESSION_FEEDBACK_SHARE_VERSION,
    Grant,
    authorize,
    seal,
    shared_session_feedback,
    unseal,
)
from core.crypto import aad, blind_index
from core.errors import AccessDeniedError, NotFoundError, OutdatedVersionError, WrongStateError
from core.models import (
    Account,
    Booking,
    BookingStatus,
    Purpose,
    Review,
    Role,
    SessionFeedback,
    TherapistProfile,
)
from core.verification import require_role

Ratings = dict[str, int | None]


@dataclass(frozen=True)
class Share:
    ratings: Ratings
    revision: str | None
    active: bool
    can_share: bool
    acknowledged_at: datetime | None = None
    reply: str | None = None


@dataclass(frozen=True)
class Received:
    ratings: Ratings
    grant_revision: str
    acknowledged_at: datetime | None
    reply: str | None


@dataclass(frozen=True)
class ExperienceSummary:
    contributors: int
    mean: Decimal


def available(session: Booking) -> bool:
    return (
        session.status == BookingStatus.BOOKED
        and session.slot.start_at + booking.SESSION <= timezone.now()
    )


def _finished(client: Account, identity: UUID) -> Booking:
    require_role(client, Role.CLIENT)
    session, _ = booking.participant(client, identity)
    if not available(session):
        raise WrongStateError
    return session


def _location(identity: UUID) -> bytes:
    return aad("core_sessionfeedback", "score", identity)


def _ratings(grant: Grant, client: Account, row: SessionFeedback) -> Ratings:
    stored: Ratings | int = json.loads(
        unseal(grant, client, _location(row.booking_id), bytes(row.score_ct))
    )
    return {"score": stored} if isinstance(stored, int) else stored


def _own_ratings(client: Account, row: SessionFeedback) -> Ratings:
    return _ratings(authorize(client, client, Purpose.SESSION_FEEDBACK), client, row)


def _reply(grant: Grant, client: Account, row: SessionFeedback) -> str | None:
    if row.reply_ct is None:
        return None
    return unseal(
        grant, client, aad("core_sessionfeedback", "reply", row.booking_id), bytes(row.reply_ct)
    ).decode()


def read(client: Account, identity: UUID) -> Ratings:
    session = _finished(client, identity)
    feedback = SessionFeedback.objects.filter(booking=session).first()
    return {"score": None} if feedback is None else _own_ratings(session.client, feedback)


def _active_owner(client: Account) -> Account:
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    return owner


@transaction.atomic
def write(client: Account, identity: UUID, scores: Ratings) -> None:
    session = _finished(client, identity)
    owner = _active_owner(client)
    existing = SessionFeedback.objects.filter(booking=session).first()
    previous = _own_ratings(owner, existing) if existing is not None else {}
    values = previous.copy()
    for name, score in scores.items():
        if score is None:
            values.pop(name, None)
        else:
            values[name] = score
    if existing is not None and previous == values:
        return
    row = existing if existing is not None else SessionFeedback(booking=session)
    row.score_ct = seal(owner, _location(identity), json.dumps(values).encode())
    if row.shared_at is not None and row.share_withdrawn_at is None:
        row.share_withdrawn_at = timezone.now()
    row.acknowledged_at = None
    row.reply_ct = None
    row.save()


@transaction.atomic
def remove(client: Account, identity: UUID) -> None:
    session = _finished(client, identity)
    _active_owner(client)
    SessionFeedback.objects.filter(booking=session).delete()


def _approved(session: Booking) -> bool:
    return TherapistProfile.objects.filter(
        account_id=session.slot.therapist_id,
        account__is_active=True,
        account__role=Role.THERAPIST,
        status=Review.APPROVED,
    ).exists()


def _revision(row: SessionFeedback) -> str:
    digest = sha256(bytes(row.score_ct))
    if row.share_withdrawn_at is not None:
        digest.update(row.share_withdrawn_at.isoformat().encode())
    return digest.hexdigest()


def _is_shared(row: SessionFeedback) -> bool:
    return (
        row.share_version == SESSION_FEEDBACK_SHARE_VERSION
        and row.shared_at is not None
        and row.share_withdrawn_at is None
    )


def share_state(client: Account, identity: UUID) -> Share:
    session = _finished(client, identity)
    row = SessionFeedback.objects.filter(booking=session).first()
    if row is None:
        return Share({"score": None}, None, False, False)
    active = _is_shared(row)
    owner = session.client
    grant = authorize(owner, owner, Purpose.SESSION_FEEDBACK)
    return Share(
        _ratings(grant, owner, row),
        _revision(row),
        active,
        _approved(session),
        row.acknowledged_at if active else None,
        _reply(grant, owner, row) if active else None,
    )


@transaction.atomic
def share(client: Account, identity: UUID, version: str, revision: str) -> None:
    session = _finished(client, identity)
    active = list(
        Account.objects.select_for_update()
        .filter(pk__in=[client.pk, session.slot.therapist_id], is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    row = SessionFeedback.objects.select_for_update().filter(booking=session).first()
    if len(active) != 2 or row is None or not _approved(session):
        raise WrongStateError
    if version != SESSION_FEEDBACK_SHARE_VERSION:
        raise OutdatedVersionError
    if _is_shared(row):
        return
    if revision != _revision(row):
        raise OutdatedVersionError
    row.share_version = version
    row.shared_at = timezone.now()
    row.share_withdrawn_at = None
    row.save(update_fields=["share_version", "shared_at", "share_withdrawn_at"])


@transaction.atomic
def withdraw(client: Account, identity: UUID) -> None:
    session = _finished(client, identity)
    _active_owner(client)
    SessionFeedback.objects.filter(
        booking=session, shared_at__isnull=False, share_withdrawn_at=None
    ).update(share_withdrawn_at=timezone.now(), acknowledged_at=None, reply_ct=None)


def _grant_revision(row: SessionFeedback) -> str:
    assert row.shared_at is not None
    digest = sha256(bytes(row.score_ct))
    digest.update(row.shared_at.isoformat().encode())
    return digest.hexdigest()


def _received_row(therapist: Account, identity: UUID, *, lock: bool = False) -> SessionFeedback:
    require_role(therapist, Role.THERAPIST)
    rows = shared_session_feedback(therapist).select_related("booking__client", "booking__slot")
    if lock:
        rows = rows.select_for_update(of=("self",))
    row = rows.filter(pk=identity).first()
    if row is None or not available(row.booking):
        raise NotFoundError
    return row


def inbox(therapist: Account, *, pending_only: bool) -> QuerySet[SessionFeedback]:
    require_role(therapist, Role.THERAPIST)
    shares = shared_session_feedback(therapist)
    if pending_only:
        shares = shares.filter(acknowledged_at=None)
    return (
        shares.select_related("booking__slot")
        .only("booking_id", "booking__slot__start_at", "acknowledged_at")
        .order_by("-shared_at", "-pk")
    )


def demo_summary_available(therapist: Account) -> bool:
    return (
        bool(settings.PRELAUNCH)
        and therapist.role == Role.THERAPIST
        and therapist.is_active
        and any(therapist.phone_index == blind_index(phone) for phone in settings.TEST_PHONES)
        and TherapistProfile.objects.filter(account=therapist, status=Review.APPROVED).exists()
    )


def experience_summary(therapist: Account) -> ExperienceSummary | None:
    if not demo_summary_available(therapist):
        raise AccessDeniedError
    now = timezone.now()
    rows = list(
        shared_session_feedback(therapist)
        .filter(
            booking__client__phone_index__in=[blind_index(phone) for phone in settings.TEST_PHONES],
            booking__slot__start_at__range=(now - timedelta(days=90), now - booking.SESSION),
        )
        .select_related("booking__client")
        .only("booking_id", "score_ct", "booking__client__wrapped_key")
        .order_by("booking__client_id", "-booking__slot__start_at", "-pk")
        .distinct("booking__client_id")
    )
    if len(rows) < 5:
        return None
    scores = []
    for row in rows:
        owner = row.booking.client
        grant = authorize(therapist, owner, Purpose.SHARED_SESSION_FEEDBACK, resource=row.pk)
        score = _ratings(grant, owner, row).get("score")
        if score is not None:
            scores.append(score)
    if len(scores) < 5:
        return None
    mean = (Decimal(sum(scores)) / len(scores)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return ExperienceSummary(len(scores), mean)


def for_therapist(therapist: Account, identity: UUID) -> Received:
    row = _received_row(therapist, identity)
    owner = row.booking.client
    grant = authorize(therapist, owner, Purpose.SHARED_SESSION_FEEDBACK, resource=identity)
    return Received(
        _ratings(grant, owner, row),
        _grant_revision(row),
        row.acknowledged_at,
        _reply(grant, owner, row),
    )


@transaction.atomic
def acknowledge(therapist: Account, identity: UUID, grant_revision: str) -> None:
    row = _received_row(therapist, identity, lock=True)
    if grant_revision != _grant_revision(row):
        raise OutdatedVersionError
    if row.acknowledged_at is None:
        row.acknowledged_at = timezone.now()
        row.save(update_fields=["acknowledged_at"])


@transaction.atomic
def reply_to_feedback(
    therapist: Account, identity: UUID, grant_revision: str, reply: str | None
) -> None:
    row = _received_row(therapist, identity, lock=True)
    if grant_revision != _grant_revision(row):
        raise OutdatedVersionError
    if reply is None:
        row.reply_ct = None
    else:
        location = aad("core_sessionfeedback", "reply", row.booking_id)
        row.reply_ct = seal(row.booking.client, location, reply.encode())
        if row.acknowledged_at is None:
            row.acknowledged_at = timezone.now()
    row.save(update_fields=["reply_ct", "acknowledged_at"])


def forget(account: Account) -> None:
    SessionFeedback.objects.filter(booking__client=account).delete()
    SessionFeedback.objects.filter(
        booking__slot__therapist=account, shared_at__isnull=False, share_withdrawn_at=None
    ).update(share_withdrawn_at=timezone.now(), acknowledged_at=None)
