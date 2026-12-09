"""Therapist availability and session booking (SPEC-0004). Thin views, as in `api.py`."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StringConstraints

from core import booking, booking_calendar, search, session_attendance, session_feedback
from core.access import SESSION_FEEDBACK_SHARE_VERSION
from core.api_calendar_files import calendar_attachment
from core.auth import current
from core.models import Booking, BookingStatus, SessionFeedback, Slot

router = Router()


class SlotOut(Schema):
    id: UUID
    start_at: datetime


class SlotIn(Schema):
    start_at: AwareDatetime  # a naive time is ambiguous: 422


class TherapistSlotOut(SlotOut):
    """The therapist's own slot: never the client's id or phone, only the first name a booked
    client chose to show, read through the access log."""

    state: Literal["open", "booked", "cancelled"]
    client_name: str = ""
    booking_id: UUID | None = None  # SPEC-0005: the booked session's id, to join its call


class WeeklyIn(SlotIn):
    weeks: int = Field(ge=1, le=booking.MAX_WEEKS)


class WeeklyOut(Schema):
    created: list[TherapistSlotOut]
    skipped: int  # weeks that overlapped another slot or passed the 60-day horizon


class BookIn(Schema):
    slot_id: UUID


class BookingOut(Schema):
    id: UUID
    therapist_id: UUID
    therapist_name: str
    start_at: datetime
    status: BookingStatus
    cancelled_by: str
    summary: bool = False  # SPEC-0005: the therapist confirmed a session summary
    feedback_available: bool


class BookingHistoryOut(BookingOut):
    changed_at: datetime | None
    refund_receipt_id: UUID | None


class SlotChangeOut(Schema):
    start_at: datetime
    status: BookingStatus
    changed_at: datetime


Rating = Annotated[int, Field(strict=True, ge=1, le=5)]
Revision = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
ReplyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]


class FeedbackCriteria(Schema):
    punctuality: Rating | None = None
    booking_ease: Rating | None = None
    communication: Rating | None = None


class FeedbackIn(FeedbackCriteria):
    score: Rating


class FeedbackOut(FeedbackCriteria):
    score: int | None


class FeedbackShareIn(Schema):
    version: Annotated[str, StringConstraints(max_length=32)]
    revision: Revision


class FeedbackShare(Schema):
    ratings: FeedbackOut
    version: str
    revision: str | None
    active: bool
    can_share: bool
    acknowledged_at: datetime | None
    reply: str | None


class ReceivedFeedback(FeedbackOut):
    grant_revision: str
    acknowledged_at: datetime | None
    reply: str | None


class FeedbackAcknowledgment(Schema):
    grant_revision: Revision


class FeedbackReply(FeedbackAcknowledgment):
    reply: ReplyText | None


class Attendance(Schema):
    result: session_attendance.Result | None


def _booking_out(b: Booking) -> BookingOut:
    return BookingOut(
        id=b.pk,
        therapist_id=b.slot.therapist_id,
        therapist_name=b.slot.therapist.therapist_profile.display_name,
        start_at=b.slot.start_at,
        status=BookingStatus(b.status),
        cancelled_by=b.cancelled_by,
        summary=getattr(b, "summary", False),  # annotated in my_bookings only
        feedback_available=session_feedback.available(b),
    )


def _slot_out(slot: Slot, names: dict[UUID, str]) -> TherapistSlotOut:
    state = slot.state  # type: ignore[attr-defined]  # annotated in my_slots
    return TherapistSlotOut(
        id=slot.pk,
        start_at=slot.start_at,
        state=state,
        client_name=names.get(slot.pk, ""),
        booking_id=slot.booking_id,  # type: ignore[attr-defined]  # annotated in my_slots
    )


@router.get("/therapists/{therapist_id}/slots", response=list[SlotOut])
def open_slots(request: HttpRequest, therapist_id: UUID) -> list[SlotOut]:
    return [SlotOut(id=s.pk, start_at=s.start_at) for s in search.open_slots(therapist_id)]


@router.post("/bookings", response={201: BookingOut})
def book(request: HttpRequest, payload: BookIn) -> Status[BookingOut]:
    return Status(201, _booking_out(booking.book(current(request).account, payload.slot_id)))


@router.post("/bookings/{booking_id}/move", response=BookingOut)
def move_booking(request: HttpRequest, booking_id: UUID, payload: BookIn) -> BookingOut:
    return _booking_out(booking.move(current(request).account, booking_id, payload.slot_id))


@router.get("/me/bookings", response=list[BookingHistoryOut])
def my_bookings(request: HttpRequest, response: HttpResponse) -> list[BookingHistoryOut]:
    response["Cache-Control"] = "no-store"
    return [
        BookingHistoryOut(
            **_booking_out(b).model_dump(),
            changed_at=b.cancelled_at,
            refund_receipt_id=getattr(b, "refund_receipt_id", None),  # annotated in my_bookings
        )
        for b in booking.my_bookings(current(request).account)
    ]


@router.get("/me/bookings/{booking_id}/feedback", response=FeedbackOut, exclude_unset=True)
def read_feedback(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> FeedbackOut:
    response["Cache-Control"] = "no-store"
    return FeedbackOut.model_validate(session_feedback.read(current(request).account, booking_id))


@router.get("/bookings/{booking_id}/attendance", response=Attendance)
def attendance(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> Attendance:
    response["Cache-Control"] = "no-store"
    return Attendance(result=session_attendance.read(current(request).account, booking_id))


@router.put("/bookings/{booking_id}/attendance", response={204: None})
def save_attendance(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, payload: Attendance
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_attendance.save(current(request).account, booking_id, payload.result)
    return Status(204, None)


@router.put("/me/bookings/{booking_id}/feedback", response={204: None})
def save_feedback(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, payload: FeedbackIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_feedback.write(
        current(request).account, booking_id, payload.model_dump(exclude_unset=True)
    )
    return Status(204, None)


@router.delete("/me/bookings/{booking_id}/feedback", response={204: None})
def remove_feedback(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_feedback.remove(current(request).account, booking_id)
    return Status(204, None)


@router.get("/me/bookings/{booking_id}/feedback/share", response=FeedbackShare, exclude_unset=True)
def feedback_share(request: HttpRequest, response: HttpResponse, booking_id: UUID) -> FeedbackShare:
    response["Cache-Control"] = "no-store"
    state = session_feedback.share_state(current(request).account, booking_id)
    return FeedbackShare(
        ratings=FeedbackOut.model_validate(state.ratings),
        version=SESSION_FEEDBACK_SHARE_VERSION,
        revision=state.revision,
        active=state.active,
        can_share=state.can_share,
        acknowledged_at=state.acknowledged_at,
        reply=state.reply,
    )


@router.put("/me/bookings/{booking_id}/feedback/share", response={204: None})
def share_feedback(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, payload: FeedbackShareIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_feedback.share(current(request).account, booking_id, payload.version, payload.revision)
    return Status(204, None)


@router.delete("/me/bookings/{booking_id}/feedback/share", response={204: None})
def withdraw_feedback_share(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_feedback.withdraw(current(request).account, booking_id)
    return Status(204, None)


class FeedbackInboxItem(Schema):
    booking_id: UUID
    appointment_at: datetime
    acknowledged_at: datetime | None

    @staticmethod
    def resolve_appointment_at(row: SessionFeedback) -> datetime:
        return row.booking.slot.start_at


@router.get("/therapist/shared-feedback", response=list[FeedbackInboxItem])
@paginate(PageNumberPagination, page_size=20)
def feedback_inbox(
    request: HttpRequest, response: HttpResponse, pending_only: bool = True
) -> QuerySet[SessionFeedback]:
    response["Cache-Control"] = "no-store"
    return session_feedback.inbox(current(request).account, pending_only=pending_only)


@router.get(
    "/therapist/shared-feedback/experience-summary",
    response=session_feedback.ExperienceSummary | None,
)
def feedback_summary(
    request: HttpRequest, response: HttpResponse
) -> session_feedback.ExperienceSummary | None:
    response["Cache-Control"] = "no-store"
    return session_feedback.experience_summary(current(request).account)


@router.get(
    "/therapist/bookings/{booking_id}/shared-feedback",
    response=ReceivedFeedback,
    exclude_unset=True,
)
def shared_feedback(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> ReceivedFeedback:
    response["Cache-Control"] = "no-store"
    result = session_feedback.for_therapist(current(request).account, booking_id)
    return ReceivedFeedback.model_validate(
        result.ratings
        | {
            "grant_revision": result.grant_revision,
            "acknowledged_at": result.acknowledged_at,
            "reply": result.reply,
        }
    )


@router.put("/therapist/bookings/{booking_id}/shared-feedback/acknowledge", response={204: None})
def acknowledge_feedback(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, payload: FeedbackAcknowledgment
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_feedback.acknowledge(current(request).account, booking_id, payload.grant_revision)
    return Status(204, None)


@router.put("/therapist/bookings/{booking_id}/shared-feedback/reply", response={204: None})
def reply_to_feedback(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, payload: FeedbackReply
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    session_feedback.reply_to_feedback(
        current(request).account, booking_id, payload.grant_revision, payload.reply
    )
    return Status(204, None)


@router.get("/me/bookings/{booking_id}/calendar")
def calendar(request: HttpRequest, booking_id: UUID) -> HttpResponse:
    contents = booking_calendar.appointment(current(request).account, booking_id)
    response = HttpResponse(contents, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = 'attachment; filename="appointment.ics"'
    return response


@router.get("/therapist/bookings/{booking_id}/calendar")
def therapist_calendar(request: HttpRequest, booking_id: UUID) -> HttpResponse:
    contents = booking_calendar.therapist_reminder(current(request).account, booking_id)
    return calendar_attachment(contents, "reminder.ics")


@router.post("/bookings/{booking_id}/cancel", response=BookingOut)
def cancel_booking(request: HttpRequest, booking_id: UUID) -> BookingOut:
    return _booking_out(booking.cancel_as_client(current(request).account, booking_id))


@router.get("/therapist/slots", response=list[TherapistSlotOut])
def my_slots(request: HttpRequest) -> list[TherapistSlotOut]:
    therapist = current(request).account
    slots = list(booking.my_slots(therapist))
    names = booking.client_names(therapist, slots)
    return [_slot_out(s, names) for s in slots]


@router.get("/therapist/slots/changes", response=list[SlotChangeOut])
def slot_changes(request: HttpRequest, response: HttpResponse) -> list[SlotChangeOut]:
    response["Cache-Control"] = "no-store"
    return [
        SlotChangeOut(
            status=BookingStatus(row.status),
            start_at=row.slot.start_at,
            changed_at=row.cancelled_at,
        )
        for row in booking.recent_changes(current(request).account)
        if row.cancelled_at is not None
    ]


@router.post("/therapist/slots", response={201: TherapistSlotOut})
def add_slot(request: HttpRequest, payload: SlotIn) -> Status[TherapistSlotOut]:
    slot = booking.add_slot(current(request).account, payload.start_at)
    return Status(201, TherapistSlotOut(id=slot.pk, start_at=slot.start_at, state="open"))


@router.post("/therapist/slots/weekly", response={201: WeeklyOut})
def add_weekly(request: HttpRequest, payload: WeeklyIn) -> Status[WeeklyOut]:
    made, skipped = booking.add_weekly(current(request).account, payload.start_at, payload.weeks)
    created = [TherapistSlotOut(id=s.pk, start_at=s.start_at, state="open") for s in made]
    return Status(201, WeeklyOut(created=created, skipped=skipped))


@router.delete("/therapist/slots/{slot_id}", response={204: None})
def remove_slot(request: HttpRequest, slot_id: UUID) -> Status[None]:
    booking.remove_slot(current(request).account, slot_id)
    return Status(204, None)


@router.post("/therapist/slots/{slot_id}/cancel", response=TherapistSlotOut)
def cancel_session(request: HttpRequest, slot_id: UUID) -> TherapistSlotOut:
    return _slot_out(booking.cancel_as_therapist(current(request).account, slot_id), {})
