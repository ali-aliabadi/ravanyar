"""Explicitly share one private note or recording with a booked therapist."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import F, QuerySet
from django.utils import timezone

from core.access import (
    JOURNAL_SHARE_VERSION,
    JOURNAL_VOICE_SHARE_VERSION,
    Grant,
    active_journal_shares,
    authorize,
    unexpired_journal_grants,
)
from core.booking import SESSION
from core.errors import IncompleteError, NotFoundError, OutdatedVersionError, WrongStateError
from core.journal import open_audio, open_body
from core.models import (
    Account,
    Booking,
    BookingStatus,
    JournalEntry,
    JournalShare,
    Purpose,
    Review,
    Role,
)
from core.verification import require_role


@dataclass(frozen=True)
class Recipient:
    booking_id: UUID
    therapist: str
    start_at: datetime


@dataclass(frozen=True)
class Receipt:
    id: UUID
    recipient: Recipient
    expires_at: datetime | None


@dataclass(frozen=True)
class State:
    version: str
    active: Receipt | None
    choices: list[Recipient]


def _recipients(owner: Account) -> QuerySet[Booking]:
    return Booking.objects.filter(
        client=owner,
        status=BookingStatus.BOOKED,
        slot__start_at__lte=timezone.now() - SESSION,
        slot__therapist__is_active=True,
        slot__therapist__role=Role.THERAPIST,
        slot__therapist__therapist_profile__status=Review.APPROVED,
    ).select_related("slot__therapist__therapist_profile")


def _recipient(booking: Booking) -> Recipient:
    profile = booking.slot.therapist.therapist_profile
    name = profile.display_name if profile.status == Review.APPROVED else ""
    return Recipient(booking_id=booking.pk, therapist=name, start_at=booking.slot.start_at)


def _entries(owner: Account) -> QuerySet[JournalEntry]:
    require_role(owner, Role.CLIENT)
    return JournalEntry.objects.filter(owner=owner, owner__is_active=True).defer(
        "body_ct", "audio_ct"
    )


def state(owner: Account, entry_id: UUID) -> State:
    entry = _entries(owner).filter(pk=entry_id).first()
    if entry is None:
        raise NotFoundError
    version = (
        JOURNAL_VOICE_SHARE_VERSION if entry.audio_format is not None else JOURNAL_SHARE_VERSION
    )
    active = (
        unexpired_journal_grants()
        .filter(entry_id=entry_id, version=version)
        .select_related("booking__slot__therapist__therapist_profile")
        .first()
    )
    if active:
        return State(
            version,
            Receipt(active.pk, _recipient(active.booking), active.expires_at),
            [],
        )
    bookings = _recipients(owner).order_by("-slot__start_at", "-id")[:30]
    return State(version, None, [_recipient(booking) for booking in bookings])


@transaction.atomic
def share(
    owner: Account,
    entry_id: UUID,
    booking_id: UUID,
    version: str,
    duration_days: int | None = None,
    *,
    revision: UUID | None = None,
) -> UUID:
    entries = _entries(owner)
    if version not in (JOURNAL_SHARE_VERSION, JOURNAL_VOICE_SHARE_VERSION):
        raise OutdatedVersionError
    voice = version == JOURNAL_VOICE_SHARE_VERSION
    if voice and duration_days is None:
        raise IncompleteError
    therapist_id = (
        _recipients(owner)
        .filter(pk=booking_id)
        .values_list("slot__therapist_id", flat=True)
        .first()
    )
    if therapist_id is None:
        raise NotFoundError
    # Account deletion locks an account before removing its grants.
    locked = list(
        Account.objects.select_for_update()
        .filter(pk__in=[owner.pk, therapist_id], is_active=True)
        .order_by("pk")
    )
    if len(locked) != 2 or not _recipients(owner).filter(pk=booking_id).exists():
        raise NotFoundError
    entry = (
        entries.select_for_update(of=("self",))
        .filter(pk=entry_id, audio_format__isnull=not voice)
        .first()
    )
    if entry is None:
        raise NotFoundError
    if entry.text_revision != revision:
        raise WrongStateError
    now = timezone.now()
    duration = timedelta(days=duration_days) if duration_days is not None else None
    current = JournalShare.objects.filter(entry=entry, withdrawn_at=None)
    current.filter(expires_at__lte=now).update(withdrawn_at=F("expires_at"))
    existing = current.first()
    if existing is not None:
        expected = existing.given_at + duration if duration is not None else None
        if (
            existing.booking_id == booking_id
            and existing.version == version
            and existing.expires_at == expected
        ):
            return existing.pk
        raise WrongStateError
    return JournalShare.objects.create(
        entry=entry,
        booking_id=booking_id,
        version=version,
        given_at=now,
        expires_at=now + duration if duration is not None else None,
    ).pk


def withdraw(owner: Account, entry_id: UUID, share_id: UUID) -> None:
    require_role(owner, Role.CLIENT)
    selected = JournalShare.objects.filter(pk=share_id, entry_id=entry_id, entry__owner=owner)
    if not selected.exists():
        raise NotFoundError
    unexpired_journal_grants().filter(pk=share_id).update(withdrawn_at=timezone.now())


def received(therapist: Account) -> QuerySet[JournalShare]:
    require_role(therapist, Role.THERAPIST)
    return (
        active_journal_shares(therapist)
        .select_related("entry", "booking__slot")
        .defer("entry__body_ct", "entry__audio_ct")
        .order_by("-given_at", "-id")
    )


def _read_entry(therapist: Account, share_id: UUID, *, voice: bool) -> tuple[Grant, JournalEntry]:
    require_role(therapist, Role.THERAPIST)
    row = (
        active_journal_shares(therapist)
        .select_for_update(of=("self",))
        .select_related("entry__owner")
        .defer("entry__body_ct" if voice else "entry__audio_ct", "entry__category_ct")
        .filter(pk=share_id, entry__audio_format__isnull=not voice)
        .first()
    )
    if row is None:
        raise NotFoundError
    grant = authorize(therapist, row.entry.owner, Purpose.JOURNAL_SHARE, resource=row.entry_id)
    return grant, row.entry


@transaction.atomic
def read(therapist: Account, share_id: UUID) -> str:
    return open_body(*_read_entry(therapist, share_id, voice=False))


@transaction.atomic
def read_recording(therapist: Account, share_id: UUID) -> tuple[str, bytes]:
    return open_audio(*_read_entry(therapist, share_id, voice=True))
