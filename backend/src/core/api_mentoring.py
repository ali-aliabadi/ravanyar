from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StrictBool, StringConstraints

from core import mentoring_feedback, mentoring_requests
from core.api_calls import CallOut
from core.auth import current
from core.models import MentoringTopic, MentorRequest, MentorRequestStatus, Review, TherapistProfile
from core.models.workshop import StudyCase, WorkshopReading

router = Router()


class RequestIn(Schema):
    mentor_id: UUID
    topic: MentoringTopic


class ReplyIn(Schema):
    accepted: StrictBool


class ProposalIn(Schema):
    start_at: AwareDatetime | None


class ConfirmedTimeIn(Schema):
    start_at: AwareDatetime


class FeedbackIn(Schema):
    next_step: mentoring_feedback.NextStep
    material: StudyCase | WorkshopReading | None = None


class FeedbackOut(Schema):
    next_step: mentoring_feedback.NextStep | None
    published_at: datetime | None
    revision: str | None
    progress: mentoring_feedback.Progress | None
    material: str | None = None


class ProgressIn(Schema):
    revision: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    progress: mentoring_feedback.Progress | None


class RequestId(Schema):
    id: UUID


class MentorRequestOut(RequestId):
    topic: MentoringTopic
    status: MentorRequestStatus
    created_at: datetime
    proposed_start: datetime | None
    confirmed_at: datetime | None

    @staticmethod
    def resolve_status(row: MentorRequest) -> MentorRequestStatus:
        if mentoring_requests.scheduled_end_has_passed(row):
            return MentorRequestStatus.ENDED
        return MentorRequestStatus(row.status)


class LearnerRequestOut(MentorRequestOut):
    mentor_name: str

    @staticmethod
    def resolve_mentor_name(row: MentorRequest) -> str:
        profile: TherapistProfile | None = getattr(row.mentor, "therapist_profile", None)
        if row.mentor.is_active and profile and profile.status == Review.APPROVED:
            return profile.display_name
        return ""


@router.get("/mentoring-requests/{identity}/calendar")
def calendar(
    request: HttpRequest, identity: UUID, minutes_before: Annotated[int, Field(ge=0, le=120)] = 30
) -> HttpResponse:
    content = mentoring_requests.calendar(current(request).account, identity, minutes_before)
    response = HttpResponse(content, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = 'attachment; filename="academic-session.ics"'
    return response


@router.get("/mentoring-requests/{identity}/call", response=CallOut)
def join_call(request: HttpRequest, response: HttpResponse, identity: UUID) -> CallOut:
    response["Cache-Control"] = "no-store"
    call = mentoring_requests.join_call(current(request).account, identity)
    return CallOut(token=call.token, role=call.role, closes_at=call.closes_at, assistant=False)


@router.get("/mentoring-requests/{identity}/feedback", response=FeedbackOut, exclude_defaults=True)
def feedback(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> mentoring_feedback.Feedback:
    response["Cache-Control"] = "no-store"
    return mentoring_feedback.read(current(request).account, identity)


@router.put("/mentoring-requests/{identity}/feedback", response={204: None})
def publish_feedback(request: HttpRequest, identity: UUID, payload: FeedbackIn) -> Status[None]:
    mentoring_feedback.write(
        current(request).account,
        identity,
        payload.next_step,
        material=payload.material,
        update_material="material" in payload.model_fields_set,
    )
    return Status(204, None)


@router.delete("/mentoring-requests/{identity}/feedback", response={204: None})
def remove_feedback(request: HttpRequest, identity: UUID) -> Status[None]:
    mentoring_feedback.write(current(request).account, identity, None)
    return Status(204, None)


@router.put("/mentoring-requests/{identity}/feedback/progress", response={204: None})
def update_progress(request: HttpRequest, identity: UUID, payload: ProgressIn) -> Status[None]:
    mentoring_feedback.set_progress(
        current(request).account, identity, payload.revision, payload.progress
    )
    return Status(204, None)


@router.get("/me/mentoring-requests", response=list[LearnerRequestOut])
@paginate(PageNumberPagination, page_size=20)
def sent(request: HttpRequest, response: HttpResponse) -> QuerySet[MentorRequest]:
    response["Cache-Control"] = "no-store"
    return mentoring_requests.sent(current(request).account)


@router.post("/me/mentoring-requests", response={201: RequestId})
def send(request: HttpRequest, payload: RequestIn) -> Status[RequestId]:
    identity = mentoring_requests.send(current(request).account, payload.mentor_id, payload.topic)
    return Status(201, RequestId(id=identity))


@router.delete("/me/mentoring-requests/{identity}", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    mentoring_requests.withdraw(current(request).account, identity)
    return Status(204, None)


@router.get("/therapist/mentoring-requests", response=list[MentorRequestOut])
@paginate(PageNumberPagination, page_size=20)
def received(request: HttpRequest, response: HttpResponse) -> QuerySet[MentorRequest]:
    response["Cache-Control"] = "no-store"
    return mentoring_requests.received(current(request).account)


@router.post("/therapist/mentoring-requests/{identity}/reply", response={204: None})
def reply(request: HttpRequest, identity: UUID, payload: ReplyIn) -> Status[None]:
    mentoring_requests.reply(current(request).account, identity, payload.accepted)
    return Status(204, None)


@router.put("/therapist/mentoring-requests/{identity}/proposal", response={204: None})
def propose(request: HttpRequest, identity: UUID, payload: ProposalIn) -> Status[None]:
    mentoring_requests.propose(current(request).account, identity, payload.start_at)
    return Status(204, None)


@router.post("/me/mentoring-requests/{identity}/confirmation", response={204: None})
def confirm(request: HttpRequest, identity: UUID, payload: ConfirmedTimeIn) -> Status[None]:
    mentoring_requests.confirm(current(request).account, identity, payload.start_at)
    return Status(204, None)


@router.post("/therapist/mentoring-requests/{identity}/cancel-confirmation", response={204: None})
def cancel_confirmation(
    request: HttpRequest, identity: UUID, payload: ConfirmedTimeIn
) -> Status[None]:
    mentoring_requests.cancel_confirmation(current(request).account, identity, payload.start_at)
    return Status(204, None)
