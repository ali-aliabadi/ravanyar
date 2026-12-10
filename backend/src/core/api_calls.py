"""SPEC-0005: joining a session's call, and its AI summary. Thin views, as in `api.py`."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StrictBool, StringConstraints

from core import (
    appointment_support,
    calls,
    notes,
    session_consent,
    session_preparation,
    session_themes,
)
from core.auth import current
from core.models import Role, SessionAiConsent

router = Router()


class CallOut(Schema):
    token: str  # LiveKit; the browser connects to /livekit on this origin
    role: str  # "client" or "therapist"
    closes_at: datetime
    assistant: bool


class CallWindowOut(Schema):
    opens_at: datetime
    closes_at: datetime
    server_now: datetime


class NoteItemOut(Schema):
    booking_id: UUID
    start_at: datetime
    status: str  # "drafted" or "confirmed"
    demo_available: bool = False


class NoteOut(Schema):
    status: str  # "drafted" or "confirmed"
    summary: str
    transcript: str  # the therapist's only, and only until they confirm
    follow_up: str | None = None
    draft_follow_up: str | None = None
    treatment_plan: str | None = None
    demo: bool = False


class NoteIn(Schema):
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    follow_up: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1200)] | None = (
        None
    )
    treatment_plan: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=2400)] | None
    ) = None


class ExerciseProgress(Schema):
    assigned: int
    completed: int


class PreviousFollowUp(Schema):
    text: str | None
    start_at: datetime | None
    exercise_progress: ExerciseProgress | None = None


class TechnicalReportIn(Schema):
    category: appointment_support.Category


class TechnicalReportOut(Schema):
    can_submit: bool
    can_report_missed: bool
    category: appointment_support.Category | None
    submitted_at: datetime | None
    shared_at: datetime | None
    reviewed_at: datetime | None
    review_version: str
    scheduling_only: bool = False


class TechnicalReviewConsent(Schema):
    version: Annotated[str, StringConstraints(max_length=32)]
    category: appointment_support.Category


class TechnicalReviewOut(Schema):
    id: UUID
    category: appointment_support.Category
    shared_at: datetime


class TechnicalReviewPage(Schema):
    items: list[TechnicalReviewOut]
    count: int


class Themes(Schema):
    themes: Annotated[list[session_themes.Theme], Field(max_length=len(session_themes.Theme))]


class RecurringTheme(Schema):
    theme: session_themes.Theme
    sessions: int


class ConsentState(Schema):
    version: str
    active: bool
    can_enable: bool


class BookingConsentIn(Schema):
    enabled: StrictBool
    version: str | None = Field(default=None, max_length=32)


class BookingConsentReceipt(Schema):
    version: str
    given_at: datetime
    withdrawn_at: datetime | None


@router.get("/bookings/{booking_id}/ai-consent", response=ConsentState)
def booking_consent(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> ConsentState:
    response["Cache-Control"] = "no-store"
    return ConsentState.model_validate(session_consent.state(current(request).account, booking_id))


@router.put("/bookings/{booking_id}/ai-consent", response=ConsentState)
def update_booking_consent(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, payload: BookingConsentIn
) -> ConsentState:
    response["Cache-Control"] = "no-store"
    state = session_consent.update(
        current(request).account, booking_id, payload.enabled, payload.version
    )
    return ConsentState.model_validate(state)


@router.get("/bookings/{booking_id}/ai-consent/history", response=list[BookingConsentReceipt])
def booking_consent_history(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> QuerySet[SessionAiConsent]:
    response["Cache-Control"] = "no-store"
    return session_consent.history(current(request).account, booking_id)


@router.get("/bookings/{booking_id}/call", response=CallOut)
def join_call(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> CallOut:
    response["Cache-Control"] = "no-store"
    call = calls.join(current(request).account, booking_id)
    return CallOut(
        token=call.token, role=call.role, closes_at=call.closes_at, assistant=call.assistant
    )


@router.get("/bookings/{booking_id}/call-window", response=CallWindowOut)
def call_window(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> calls.CallWindow:
    response["Cache-Control"] = "no-store"
    return calls.window(current(request).account, booking_id)


@router.get("/therapist/notes", response=list[NoteItemOut], exclude_defaults=True)
def my_notes(request: HttpRequest, response: HttpResponse) -> list[NoteItemOut]:
    response["Cache-Control"] = "no-store"
    return [
        NoteItemOut(booking_id=n.pk, start_at=n.booking.slot.start_at, status=n.status)
        for n in notes.list_for_therapist(current(request).account)
    ]


@router.get("/therapist/notes/manual", response=list[NoteItemOut], exclude_defaults=True)
def available_manual(request: HttpRequest, response: HttpResponse) -> list[NoteItemOut]:
    response["Cache-Control"] = "no-store"
    return [
        NoteItemOut(
            booking_id=b.pk,
            start_at=b.slot.start_at,
            status="manual",
            demo_available=not getattr(b, "has_note", True) and notes.demo_eligible(b),
        )
        for b in notes.available_for_manual(current(request).account)
    ]


@router.get(
    "/therapist/bookings/{booking_id}/previous-follow-up",
    response=PreviousFollowUp,
    exclude_defaults=True,
)
def previous_follow_up(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> session_preparation.PreviousFollowUp:
    response["Cache-Control"] = "no-store"
    return session_preparation.previous_follow_up(current(request).account, booking_id)


@router.get("/therapist/bookings/{booking_id}/recurring-themes", response=list[RecurringTheme])
def recurring_themes(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> list[session_themes.Recurrence]:
    response["Cache-Control"] = "no-store"
    return session_themes.recurring(current(request).account, booking_id)


@router.get("/bookings/{booking_id}/technical-report", response=TechnicalReportOut)
def technical_report(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> appointment_support.Report:
    response["Cache-Control"] = "no-store"
    return appointment_support.read(current(request).account, booking_id)


@router.put("/bookings/{booking_id}/technical-report", response={204: None})
def submit_technical_report(
    request: HttpRequest, booking_id: UUID, payload: TechnicalReportIn
) -> Status[None]:
    appointment_support.submit(current(request).account, booking_id, payload.category)
    return Status(204, None)


@router.delete("/bookings/{booking_id}/technical-report", response={204: None})
def withdraw_technical_report(request: HttpRequest, booking_id: UUID) -> Status[None]:
    appointment_support.withdraw(current(request).account, booking_id)
    return Status(204, None)


@router.put("/bookings/{booking_id}/technical-report/review", response={204: None})
def share_technical_report(
    request: HttpRequest, booking_id: UUID, payload: TechnicalReviewConsent
) -> Status[None]:
    appointment_support.share_for_review(
        current(request).account, booking_id, payload.version, payload.category
    )
    return Status(204, None)


@router.delete("/bookings/{booking_id}/technical-report/review", response={204: None})
def withdraw_technical_review(request: HttpRequest, booking_id: UUID) -> Status[None]:
    appointment_support.withdraw_review(current(request).account, booking_id)
    return Status(204, None)


@router.get("/admin/appointment-support-reviews", response=TechnicalReviewPage)
def appointment_support_queue(
    request: HttpRequest, response: HttpResponse, page: Annotated[int, Field(ge=1)] = 1
) -> TechnicalReviewPage:
    response["Cache-Control"] = "no-store"
    items, count = appointment_support.review_queue(current(request).account, page)
    return TechnicalReviewPage(
        items=[TechnicalReviewOut.model_validate(row) for row in items], count=count
    )


@router.post("/admin/appointment-support-reviews/{review_id}", response={204: None})
def acknowledge_technical_review(request: HttpRequest, review_id: UUID) -> Status[None]:
    appointment_support.acknowledge(current(request).account, review_id)
    return Status(204, None)


@router.get(
    "/bookings/{booking_id}/note", response=NoteOut, exclude_none=True, exclude_defaults=True
)
def read_note(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> notes.NoteContents:
    response["Cache-Control"] = "no-store"
    account = current(request).account
    if account.role == Role.THERAPIST:
        return notes.for_therapist(account, booking_id)
    return notes.for_client(account, booking_id)


@router.get("/bookings/{booking_id}/note/themes", response=Themes)
def note_themes(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> Themes:
    response["Cache-Control"] = "no-store"
    return Themes(themes=session_themes.read(current(request).account, booking_id))


@router.put("/bookings/{booking_id}/note/themes", response={204: None})
def save_note_themes(request: HttpRequest, booking_id: UUID, payload: Themes) -> Status[None]:
    session_themes.write(current(request).account, booking_id, payload.themes)
    return Status(204, None)


@router.put("/bookings/{booking_id}/note", response={204: None})
def confirm_note(request: HttpRequest, booking_id: UUID, payload: NoteIn) -> Status[None]:
    notes.confirm(
        current(request).account,
        booking_id,
        payload.summary,
        payload.follow_up,
        treatment_plan=payload.treatment_plan,
    )
    return Status(204, None)


@router.post("/bookings/{booking_id}/note/manual", response={204: None})
def publish_manual(request: HttpRequest, booking_id: UUID, payload: NoteIn) -> Status[None]:
    notes.publish_manual(
        current(request).account,
        booking_id,
        payload.summary,
        payload.follow_up,
        treatment_plan=payload.treatment_plan,
    )
    return Status(204, None)


@router.post("/bookings/{booking_id}/note/demo", response={204: None})
def create_demo_note(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    notes.create_demo(current(request).account, booking_id)
    return Status(204, None)


@router.delete("/bookings/{booking_id}/note", response={204: None})
def discard_note(request: HttpRequest, booking_id: UUID) -> Status[None]:
    notes.discard(current(request).account, booking_id)
    return Status(204, None)
