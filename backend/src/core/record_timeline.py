"""A metadata-only chronology generated from the client's existing care records."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import cast
from uuid import UUID

from django.core.paginator import Paginator
from django.db.models import F, Model, QuerySet, Value

from core.access import authorize
from core.models import (
    Account,
    AssessmentResult,
    CareGoal,
    Exercise,
    NoteStatus,
    Purpose,
    Role,
    SessionNote,
)
from core.verification import require_role


class Kind(StrEnum):
    SESSION_NOTE = "session_note"
    ASSESSMENT = "assessment"
    GOAL = "goal"
    EXERCISE = "exercise"


@dataclass(frozen=True)
class Event:
    kind: Kind
    booking_id: UUID
    at: datetime


def _entries(
    rows: QuerySet[Model], kind: Kind, recorded_at: str
) -> QuerySet[Model, tuple[UUID, UUID, datetime, str]]:
    projection = (
        rows.order_by()
        .annotate(timeline_at=F(recorded_at), timeline_kind=Value(kind.value))
        .values_list("pk", "booking_id", "timeline_at", "timeline_kind")
    )
    # These named fields have the same database types across every source model.
    return cast("QuerySet[Model, tuple[UUID, UUID, datetime, str]]", projection)


def for_client(client: Account, number: int) -> tuple[list[Event], int]:
    require_role(client, Role.CLIENT)
    authorize(client, client, Purpose.RECORD_TIMELINE)
    owned = {"booking__client": client, "booking__client__is_active": True}
    notes = _entries(
        SessionNote.objects.filter(
            **owned, status=NoteStatus.CONFIRMED, confirmed_at__isnull=False
        ),
        Kind.SESSION_NOTE,
        "confirmed_at",
    )
    assessments = _entries(AssessmentResult.objects.filter(**owned), Kind.ASSESSMENT, "created_at")
    goals = _entries(CareGoal.objects.filter(**owned), Kind.GOAL, "created_at")
    exercises = _entries(Exercise.objects.filter(**owned), Kind.EXERCISE, "created_at")
    ordered = notes.union(assessments, goals, exercises, all=True).order_by(
        "-timeline_at", "timeline_kind", "pk"
    )
    page = Paginator(ordered, 20).get_page(number)
    return [
        Event(Kind(kind), booking, at) for _, booking, at, kind in page.object_list
    ], page.paginator.count
