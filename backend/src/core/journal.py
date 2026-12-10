"""Client-only encrypted text and voice journal entries."""

from dataclasses import dataclass
from datetime import date, time, timedelta
from enum import StrEnum
from typing import Literal, cast
from uuid import UUID, uuid4

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.access import Grant, authorize, seal, unexpired_journal_grants, unseal
from core.calendar_files import Frequency, private_event
from core.crypto import aad, blind_index
from core.errors import (
    AccessDeniedError,
    BadAudioError,
    BadDeadlineError,
    NotFoundError,
    WrongStateError,
)
from core.models import (
    Account,
    JournalAudioFormat,
    JournalEntry,
    JournalShare,
    MoodCheckIn,
    Purpose,
    Role,
)
from core.planner_dates import at_tehran_time, history_bounds, tehran_today, validate_deadline
from core.verification import require_role

AUDIO_LIMIT = 2 * 1024 * 1024


class Category(StrEnum):
    WORK = "work"
    RELATIONSHIPS = "relationships"
    SLEEP = "sleep"
    OTHER = "other"


type ReminderFrequency = Literal["daily", "weekly"]
type HistoryDays = Literal[7, 28, 90]


def reminder(owner: Account, start_on: date, at: time, frequency: ReminderFrequency) -> str:
    require_role(owner, Role.CLIENT)
    validate_deadline(start_on)
    start = at_tehran_time(start_on, at)
    now = timezone.now()
    if start <= now:
        raise WrongStateError
    recurrence: tuple[Frequency, int] = ("DAILY", 28) if frequency == "daily" else ("WEEKLY", 8)
    return private_event(
        uid=f"{uuid4()}@reminder.invalid",
        summary="Personal reminder",
        product="Personal Calendar",
        created=now,
        start=start,
        reminder_minutes=0,
        recurrence=recurrence,
    )


def voice_uploads(owner: Account) -> bool:
    require_role(owner, Role.CLIENT)
    return bool(settings.VOICE_JOURNAL_UPLOADS)


def _location(entry_id: UUID, field: str) -> bytes:
    return aad("core_journalentry", field, entry_id)


def _new_entry(owner: Account) -> JournalEntry:
    require_role(owner, Role.CLIENT)
    # Account deletion locks this row before it clears the key and deletes the entries.
    current = Account.objects.select_for_update().get(pk=owner.pk)
    if not current.is_active:
        raise AccessDeniedError
    return JournalEntry(owner=current)


@transaction.atomic
def create(owner: Account, body: str, category: Category | None = None) -> JournalEntry:
    entry = _new_entry(owner)
    entry.body_ct = seal(entry.owner, _location(entry.pk, "body"), body.encode())
    _apply_category(entry, category)
    entry.save(force_insert=True)
    return entry


def _audio_format(audio: bytes) -> JournalAudioFormat:
    if not 47 <= len(audio) <= AUDIO_LIMIT:
        raise BadAudioError
    header = audio[:4096]
    if header.startswith(b"OggS\0") and b"OpusHead" in header:
        return JournalAudioFormat.OGG
    if header.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in header and b"A_OPUS" in header:
        return JournalAudioFormat.WEBM
    raise BadAudioError


@transaction.atomic
def create_audio(owner: Account, audio: bytes, category: Category | None = None) -> JournalEntry:
    if not voice_uploads(owner):
        raise AccessDeniedError
    entry = _new_entry(owner)
    entry.audio_format = _audio_format(audio)
    entry.body_ct = seal(entry.owner, _location(entry.pk, "body"), b"")
    entry.audio_ct = seal(entry.owner, _location(entry.pk, "audio"), audio)
    _apply_category(entry, category)
    entry.save(force_insert=True)
    return entry


def _category_index(owner: Account, category: Category) -> str:
    return blind_index(f"journal-category:{owner.pk}:{category}")


def _apply_category(entry: JournalEntry, category: Category | None) -> None:
    entry.category_ct = (
        seal(entry.owner, _location(entry.pk, "category"), category.encode()) if category else None
    )
    entry.category_index = _category_index(entry.owner, category) if category else None


def list_dates(
    owner: Account,
    category: Category | None = None,
    *,
    days: HistoryDays | None = None,
    day: date | None = None,
) -> QuerySet[JournalEntry]:
    require_role(owner, Role.CLIENT)
    authorize(owner, owner, Purpose.JOURNAL)
    entries = JournalEntry.objects.filter(owner=owner, owner__is_active=True)
    if category is not None:
        entries = entries.filter(category_index=_category_index(owner, category))
    if day is not None:
        if day.year < 2 or day > tehran_today():
            raise BadDeadlineError
        start = at_tehran_time(day, time.min)
        end = at_tehran_time(day + timedelta(days=1), time.min)
        entries = entries.filter(created_at__gte=start, created_at__lt=end)
    elif days is not None:
        start, end = history_bounds(days)
        entries = entries.filter(created_at__gte=start, created_at__lt=end)
    return entries.defer("body_ct", "audio_ct", "category_ct").order_by("-created_at", "-id")


@dataclass(frozen=True)
class ActivityWindow:
    start_on: date
    end_on: date
    categories: dict[Category, int]
    uncategorized: int


def category_activity(owner: Account) -> list[ActivityWindow]:
    require_role(owner, Role.CLIENT)
    authorize(owner, owner, Purpose.JOURNAL)
    end = tehran_today() + timedelta(days=1)
    week = timedelta(days=7)
    starts = [end - weeks * week for weeks in range(4, 0, -1)]
    bounds = [at_tehran_time(day, time.min) for day in [*starts, end]]
    count_fields = {
        f"period_{index}": Count(
            "id", filter=Q(created_at__gte=bounds[index], created_at__lt=bounds[index + 1])
        )
        for index in range(len(starts))
    }
    rows = (
        JournalEntry.objects.filter(
            owner=owner, owner__is_active=True, created_at__gte=bounds[0], created_at__lt=bounds[-1]
        )
        .values("category_index")
        .annotate(**count_fields)
    )
    counts: dict[str | None, dict[str, int]] = {
        row["category_index"]: {field: cast(int, row.get(field, 0)) for field in count_fields}
        for row in rows
    }
    categories = {
        category: counts.get(_category_index(owner, category), {}) for category in Category
    }
    uncategorized = counts.get(None, {})
    return [
        ActivityWindow(
            start,
            start + timedelta(days=6),
            {category: row.get(field, 0) for category, row in categories.items()},
            uncategorized.get(field, 0),
        )
        for start, field in zip(starts, count_fields, strict=True)
    ]


def _own_entry(owner: Account, entry_id: UUID, *skip: str) -> JournalEntry:
    require_role(owner, Role.CLIENT)
    entry = (
        JournalEntry.objects.select_related("owner")
        .defer(*skip)
        .filter(pk=entry_id, owner=owner, owner__is_active=True)
        .first()
    )
    if entry is None:
        raise NotFoundError
    return entry


def read(owner: Account, entry_id: UUID) -> tuple[JournalEntry, str, Category | None]:
    entry = _own_entry(owner, entry_id, "audio_ct")
    grant = authorize(owner, entry.owner, Purpose.JOURNAL)
    category = (
        Category(
            unseal(
                grant, entry.owner, _location(entry.pk, "category"), bytes(entry.category_ct)
            ).decode()
        )
        if entry.category_ct is not None
        else None
    )
    return entry, open_body(grant, entry), category


def set_category(owner: Account, entry_id: UUID, category: Category | None) -> None:
    entry = _own_entry(owner, entry_id, "body_ct", "audio_ct", "category_ct")
    _apply_category(entry, category)
    updated = JournalEntry.objects.filter(pk=entry.pk, owner=owner, owner__is_active=True).update(
        category_index=entry.category_index, category_ct=entry.category_ct
    )
    if not updated:
        raise NotFoundError


@transaction.atomic
def set_text(owner: Account, entry_id: UUID, body: str, revision: UUID | None) -> None:
    require_role(owner, Role.CLIENT)
    current = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if current is None:
        raise NotFoundError
    entry = (
        JournalEntry.objects.select_for_update()
        .filter(pk=entry_id, owner=current, audio_format=None)
        .only("text_revision")
        .first()
    )
    if entry is None:
        raise NotFoundError
    if entry.text_revision != revision or unexpired_journal_grants().filter(entry=entry).exists():
        raise WrongStateError
    entry.body_ct = seal(current, _location(entry.pk, "body"), body.encode())
    entry.text_revision = uuid4()
    entry.save(update_fields=["body_ct", "text_revision"])


def set_audio_text(owner: Account, entry_id: UUID, body: str) -> None:
    entry = _own_entry(owner, entry_id, "body_ct", "audio_ct", "category_ct")
    if not entry.audio_format:
        raise NotFoundError
    updated = JournalEntry.objects.filter(pk=entry.pk, owner=owner, owner__is_active=True).update(
        body_ct=seal(entry.owner, _location(entry.pk, "body"), body.encode())
    )
    if not updated:
        raise NotFoundError


def open_body(grant: Grant, entry: JournalEntry) -> str:
    if grant.purpose == Purpose.JOURNAL_SHARE and (
        grant.resource != entry.pk or entry.audio_format is not None
    ):
        raise AccessDeniedError
    return unseal(grant, entry.owner, _location(entry.pk, "body"), bytes(entry.body_ct)).decode()


def read_audio(owner: Account, entry_id: UUID) -> tuple[str, bytes]:
    entry = _own_entry(owner, entry_id, "body_ct", "category_ct")
    return open_audio(authorize(owner, entry.owner, Purpose.JOURNAL), entry)


def open_audio(grant: Grant, entry: JournalEntry) -> tuple[str, bytes]:
    if grant.purpose == Purpose.JOURNAL_SHARE and grant.resource != entry.pk:
        raise AccessDeniedError
    if entry.audio_format is None or entry.audio_ct is None:
        raise NotFoundError
    return entry.audio_format, unseal(
        grant, entry.owner, _location(entry.pk, "audio"), bytes(entry.audio_ct)
    )


def delete(owner: Account, entry_id: UUID) -> None:
    require_role(owner, Role.CLIENT)
    deleted, _ = JournalEntry.objects.filter(pk=entry_id, owner=owner).delete()
    if not deleted:
        raise NotFoundError


def forget(owner: Account) -> None:
    JournalShare.objects.filter(booking__slot__therapist=owner).delete()
    JournalEntry.objects.filter(owner=owner).delete()
    MoodCheckIn.objects.filter(owner=owner).delete()
