from datetime import datetime
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import StrictBool

from core import mentoring_requests
from core.auth import current
from core.models import MentoringTopic, MentorRequest, MentorRequestStatus, Review, TherapistProfile

router = Router()


class RequestIn(Schema):
    mentor_id: UUID
    topic: MentoringTopic


class ReplyIn(Schema):
    accepted: StrictBool


class RequestId(Schema):
    id: UUID


class MentorRequestOut(RequestId):
    topic: MentoringTopic
    status: MentorRequestStatus
    created_at: datetime


class LearnerRequestOut(MentorRequestOut):
    mentor_name: str

    @staticmethod
    def resolve_mentor_name(row: MentorRequest) -> str:
        profile: TherapistProfile | None = getattr(row.mentor, "therapist_profile", None)
        if row.mentor.is_active and profile and profile.status == Review.APPROVED:
            return profile.display_name
        return ""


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
