"""A metadata-only chronology generated from the client's existing care records."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import cast
from uuid import UUID

from django.core.paginator import Paginator
from django.db.models import F, Model, OuterRef, Q, QuerySet, Subquery, Value
from django.db.models.functions import Coalesce, Least
from django.utils import timezone

from core.access import authorize
from core.models import (
    Account,
    AssessmentResult,
    CareGoal,
    Exercise,
    NoteStatus,
    Purpose,
    Referral,
    Role,
    SessionNote,
    SessionNoteChange,
)
from core.planner_dates import history_bounds
from core.verification import require_role


class Kind(StrEnum):
    SESSION_NOTE = "session_note"
    SESSION_NOTE_UPDATE = "session_note_update"
    ASSESSMENT = "assessment"
    GOAL = "goal"
    EXERCISE = "exercise"
    REFERRAL_SHARED = "referral_shared"
    REFERRAL_ENDED = "referral_ended"


@dataclass(frozen=True)
class Event:
    kind: Kind
    entry_id: UUID
    booking_id: UUID
    at: datetime


def _entries(
    rows: QuerySet[Model],
    kind: Kind,
    recorded_at: str,
    window: tuple[datetime, datetime] | None,
    booking_field: str = "booking_id",
) -> QuerySet[Model, tuple[UUID, UUID, datetime, str]]:
    timeline = rows.order_by().annotate(timeline_at=F(recorded_at), timeline_kind=Value(kind.value))
    if window is not None:
        start, end = window
        timeline = timeline.filter(timeline_at__gte=start, timeline_at__lt=end)
    projection = timeline.values_list("pk", booking_field, "timeline_at", "timeline_kind")
    # These named fields have the same database types across every source model.
    return cast("QuerySet[Model, tuple[UUID, UUID, datetime, str]]", projection)


def for_client(
    client: Account, number: int, kind: Kind | None = None, *, days: int | None = None
) -> tuple[list[Event], int]:
    require_role(client, Role.CLIENT)
    authorize(client, client, Purpose.RECORD_TIMELINE)
    owned = {"booking__client": client, "booking__client__is_active": True}
    window = history_bounds(days) if days is not None else None
    first_saved = (
        SessionNoteChange.objects.filter(note_id=OuterRef("pk"))
        .order_by("previous_at", "pk")
        .values("previous_at")[:1]
    )
    confirmed = SessionNote.objects.filter(
        **owned, status=NoteStatus.CONFIRMED, confirmed_at__isnull=False
    )
    notes = _entries(
        confirmed.annotate(first_saved=Coalesce(Subquery(first_saved), "confirmed_at")),
        Kind.SESSION_NOTE,
        "first_saved",
        window,
    )
    note_updates = _entries(
        SessionNoteChange.objects.filter(note_id__in=confirmed.values("pk")),
        Kind.SESSION_NOTE_UPDATE,
        "changed_at",
        window,
        "note_id",
    )
    assessments = _entries(
        AssessmentResult.objects.filter(**owned), Kind.ASSESSMENT, "created_at", window
    )
    goals = _entries(CareGoal.objects.filter(**owned), Kind.GOAL, "created_at", window)
    exercises = _entries(Exercise.objects.filter(**owned), Kind.EXERCISE, "created_at", window)
    shared = Referral.objects.filter(**owned, shared_at__isnull=False)
    ended = shared.filter(Q(closed_at__isnull=False) | Q(expires_at__lte=timezone.now())).annotate(
        ended_at=Least(Coalesce("closed_at", "expires_at"), "expires_at")
    )
    referrals = _entries(shared, Kind.REFERRAL_SHARED, "shared_at", window)
    access_ends = _entries(ended, Kind.REFERRAL_ENDED, "ended_at", window)
    by_kind = {
        Kind.SESSION_NOTE: notes,
        Kind.SESSION_NOTE_UPDATE: note_updates,
        Kind.ASSESSMENT: assessments,
        Kind.GOAL: goals,
        Kind.EXERCISE: exercises,
        Kind.REFERRAL_SHARED: referrals,
        Kind.REFERRAL_ENDED: access_ends,
    }
    selected = (
        by_kind[kind]
        if kind is not None
        else notes.union(
            note_updates, assessments, goals, exercises, referrals, access_ends, all=True
        )
    )
    ordered = selected.order_by("-timeline_at", "timeline_kind", "pk")
    page = Paginator(ordered, 20).get_page(number)
    return [
        Event(Kind(kind), entry, booking, at) for entry, booking, at, kind in page.object_list
    ], page.paginator.count
