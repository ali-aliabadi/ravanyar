"""Retain the thread of care when the same therapist sees a client again."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.utils import timezone

from core import exercises, notes
from core.booking import CLOSES
from core.errors import WrongStateError
from core.models import Account, Booking, BookingStatus, NoteStatus, SessionNote


@dataclass(frozen=True)
class PreviousFollowUp:
    text: str | None = None
    start_at: datetime | None = None
    exercise_progress: exercises.Progress | None = None


def previous_follow_up(therapist: Account, booking_id: UUID) -> PreviousFollowUp:
    target = exercises.booked_session(therapist, booking_id)
    cutoff = timezone.now() - CLOSES
    if target.slot.start_at <= cutoff:
        raise WrongStateError
    previous = (
        Booking.objects.filter(
            status=BookingStatus.BOOKED,
            slot__therapist=therapist,
            client_id=target.client_id,
            slot__start_at__lt=target.slot.start_at,
        )
        .order_by("-slot__start_at", "-id")
        .values_list("pk", "slot__start_at")
        .first()
    )
    if previous is None or previous[1] > cutoff:
        return PreviousFollowUp()
    previous_id, start_at = previous
    note = (
        SessionNote.objects.select_related("booking__client", "booking__slot")
        .defer(
            "summary_ct", "transcript_ct", "draft_follow_up_ct", "treatment_plan_ct", "themes_ct"
        )
        .filter(
            pk=previous_id,
            status=NoteStatus.CONFIRMED,
            follow_up_ct__isnull=False,
        )
        .first()
    )
    progress = exercises.progress(therapist, previous_id)
    if note is None:
        return PreviousFollowUp(exercise_progress=progress)
    return PreviousFollowUp(notes.confirmed_follow_up(note, therapist), start_at, progress)
