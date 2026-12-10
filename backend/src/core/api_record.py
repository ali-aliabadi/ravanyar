from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import BeforeValidator, Field, StringConstraints, field_validator, model_validator

from core import (
    assessments,
    care_goals,
    record_profile,
    record_sharing,
    record_timeline,
    trusted_contact,
)
from core.access import VISIBLE_CLINICAL_READS, HistoryDays, own_clinical_history
from core.auth import current
from core.crypto import latin_digits
from core.models import AccessLog, Purpose, Review, TherapistProfile
from core.resources import ResourceId

router = Router()
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Background = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Page = Annotated[int, Field(ge=1)]
InterestScore = Annotated[int, Field(strict=True, ge=0, le=10)]


class RecordProfile(Schema):
    goals: ShortText
    background: Background
    medications: ShortText


class RecordProfileHistory(Schema):
    items: list[record_profile.ProfileChange]
    count: int


def _normalize_number(value: object) -> object:
    return latin_digits(value.strip()) if isinstance(value, str) else value


class TrustedContactIn(Schema):
    number: Annotated[
        str,
        StringConstraints(strict=True, max_length=16, pattern=r"^\+?[0-9]{7,15}$"),
        BeforeValidator(_normalize_number),
    ]


class TrustedContactOut(Schema):
    number: str | None


class GoalIn(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=280)]
    review_on: date | None = None


class GoalId(Schema):
    id: UUID


class GoalUpdate(Schema):
    state: care_goals.State
    review_on: date | None = None


class GoalOut(GoalIn, GoalId, GoalUpdate):
    created_at: datetime
    updated_at: datetime


class GoalPage(Schema):
    items: list[GoalOut]
    count: int


class GoalEvent(Schema):
    state: care_goals.State
    occurred_at: datetime


class GoalHistory(Schema):
    items: list[GoalEvent]
    count: int


class AssessmentFields(Schema):
    instrument: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    assessed_on: date
    result: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    instrument_version: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""


class ProfessionalReport(Schema):
    scores: Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)] = ""
    interpretation: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class CareerScores(Schema):
    realistic: InterestScore
    investigative: InterestScore
    artistic: InterestScore
    social: InterestScore
    enterprising: InterestScore
    conventional: InterestScore


class AssessmentIn(AssessmentFields):
    resource_id: ResourceId | None = None
    professional: ProfessionalReport | None = None
    career_interest_scores: CareerScores | None = None

    @model_validator(mode="after")
    def scores_match_edition(self) -> Self:
        if self.career_interest_scores is not None and (
            self.instrument != assessments.CAREER_INSTRUMENT
            or self.instrument_version != assessments.CAREER_EDITION
        ):
            raise ValueError("Career-interest scores require the paper short form.")
        return self


class ResourceLink(Schema):
    id: ResourceId
    title: str
    url: str


class Assessment(AssessmentFields):
    resource: ResourceLink | None = None
    career_interest_scores: CareerScores | None = None


class AssessmentPage(Schema):
    items: list[Assessment]
    count: int


class SessionAssessment(Schema):
    start_at: datetime
    assessment: Assessment | None
    professional: ProfessionalReport | None = None


class TimelineEvent(Schema):
    kind: record_timeline.Kind
    entry_id: UUID
    booking_id: UUID
    at: datetime


class TimelinePage(Schema):
    items: list[TimelineEvent]
    count: int


class ActiveShare(Schema):
    id: UUID
    kind: record_sharing.Kind
    resource_id: UUID
    recipient: str
    given_at: datetime | None
    expires_at: datetime | None


class ActiveSharePage(Schema):
    items: list[ActiveShare]
    count: int


@router.get("/me/record/sharing", response=ActiveSharePage)
def current_sharing(
    request: HttpRequest, response: HttpResponse, page: Page = 1
) -> ActiveSharePage:
    response["Cache-Control"] = "no-store"
    items, count = record_sharing.for_client(current(request).account, page)
    return ActiveSharePage(items=[ActiveShare.model_validate(item) for item in items], count=count)


@router.get("/me/record/timeline", response=TimelinePage)
def timeline(
    request: HttpRequest,
    response: HttpResponse,
    page: Page = 1,
    kind: record_timeline.Kind | None = None,
    days: Literal["7", "30", "90"] | None = None,
) -> TimelinePage:
    response["Cache-Control"] = "no-store"
    items, count = record_timeline.for_client(
        current(request).account, page, kind, days=int(days) if days is not None else None
    )
    return TimelinePage(items=[TimelineEvent.model_validate(item) for item in items], count=count)


@router.get("/me/trusted-contact", response=TrustedContactOut)
def trusted_contact_number(request: HttpRequest, response: HttpResponse) -> TrustedContactOut:
    response["Cache-Control"] = "no-store"
    return TrustedContactOut(number=trusted_contact.read(current(request).account))


@router.put("/me/trusted-contact", response={204: None})
def save_trusted_contact(request: HttpRequest, payload: TrustedContactIn) -> Status[None]:
    trusted_contact.write(current(request).account, payload.number)
    return Status(204, None)


@router.delete("/me/trusted-contact", response={204: None})
def remove_trusted_contact(request: HttpRequest) -> Status[None]:
    trusted_contact.write(current(request).account, None)
    return Status(204, None)


@router.get("/me/record/assessments", response=AssessmentPage, exclude_defaults=True)
def client_assessments(
    request: HttpRequest, response: HttpResponse, page: Page = 1
) -> AssessmentPage:
    response["Cache-Control"] = "no-store"
    items, count = assessments.for_client(current(request).account, page)
    return AssessmentPage(items=[Assessment.model_validate(item) for item in items], count=count)


@router.get("/me/record/assessments/{identity}", response=Assessment, exclude_defaults=True)
def client_assessment(request: HttpRequest, response: HttpResponse, identity: UUID) -> Assessment:
    response["Cache-Control"] = "no-store"
    item = assessments.read_for_client(current(request).account, identity)
    return Assessment.model_validate(item)


@router.get(
    "/therapist/assessments/{booking_id}", response=SessionAssessment, exclude_defaults=True
)
def session_assessment(
    request: HttpRequest, response: HttpResponse, booking_id: UUID
) -> assessments.AppointmentResult:
    response["Cache-Control"] = "no-store"
    return assessments.for_appointment(current(request).account, booking_id)


@router.put("/therapist/assessments/{booking_id}", response={204: None})
def record_assessment(
    request: HttpRequest, booking_id: UUID, payload: AssessmentIn
) -> Status[None]:
    scores = payload.career_interest_scores
    result = assessments.Result(
        payload.instrument,
        payload.assessed_on,
        payload.result,
        payload.instrument_version,
        career_interest_scores=assessments.CareerScores(**scores.model_dump())
        if scores is not None
        else None,
    )
    report = payload.professional
    assessments.save(
        current(request).account,
        booking_id,
        result,
        resource_id=payload.resource_id,
        professional=assessments.ProfessionalReport(report.scores, report.interpretation)
        if report is not None
        else None,
        fields_to_update=payload.model_fields_set,
    )
    return Status(204, None)


@router.delete("/therapist/assessments/{booking_id}", response={204: None})
def remove_assessment(request: HttpRequest, booking_id: UUID) -> Status[None]:
    assessments.remove(current(request).account, booking_id)
    return Status(204, None)


def _goal_page(items: list[care_goals.Entry], count: int) -> GoalPage:
    return GoalPage(items=[GoalOut.model_validate(item) for item in items], count=count)


@router.get("/me/record/goals", response=GoalPage, exclude_defaults=True)
def client_goals(request: HttpRequest, response: HttpResponse, page: Page = 1) -> GoalPage:
    response["Cache-Control"] = "no-store"
    return _goal_page(*care_goals.for_client(current(request).account, page))


@router.get("/care-goals/{goal_id}/history", response=GoalHistory)
def goal_history(
    request: HttpRequest, response: HttpResponse, goal_id: UUID, page: Page = 1
) -> GoalHistory:
    response["Cache-Control"] = "no-store"
    events, count = care_goals.history(current(request).account, goal_id, page)
    return GoalHistory(items=[GoalEvent.model_validate(event) for event in events], count=count)


@router.get("/therapist/care-goals/{booking_id}", response=GoalPage, exclude_defaults=True)
def session_goals(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, page: Page = 1
) -> GoalPage:
    response["Cache-Control"] = "no-store"
    return _goal_page(*care_goals.for_session(current(request).account, booking_id, page))


@router.post("/therapist/care-goals/{booking_id}", response={201: GoalId})
def add_goal(request: HttpRequest, booking_id: UUID, payload: GoalIn) -> Status[GoalId]:
    goal = care_goals.create(current(request).account, booking_id, payload.text, payload.review_on)
    return Status(201, GoalId(id=goal))


@router.put("/therapist/care-goals/{goal_id}/status", response={204: None})
def change_goal(request: HttpRequest, goal_id: UUID, payload: GoalUpdate) -> Status[None]:
    care_goals.change(
        current(request).account,
        goal_id,
        payload.state,
        payload.review_on,
        update_review="review_on" in payload.model_fields_set,
    )
    return Status(204, None)


class ClinicalRead(Schema):
    at: datetime
    purpose: Purpose
    therapist: str

    @staticmethod
    def resolve_therapist(row: AccessLog) -> str:
        profile: TherapistProfile | None = getattr(row.actor, "therapist_profile", None)
        if profile and row.actor.is_active and profile.status == Review.APPROVED:
            return profile.display_name
        return ""


class AccessHistoryFilter(Schema):
    purpose: Purpose | None = None
    days: HistoryDays | None = None

    @field_validator("purpose")
    @classmethod
    def visible_purpose(cls, value: Purpose | None) -> Purpose | None:
        if value is not None and value not in VISIBLE_CLINICAL_READS:
            raise ValueError("Choose a purpose visible in clinical access history")
        return value


@router.get("/me/record/access-history", response=list[ClinicalRead])
@paginate(PageNumberPagination, page_size=20)
def access_history(request: HttpRequest, response: HttpResponse) -> QuerySet[AccessLog]:
    response["Cache-Control"] = "no-store"
    return own_clinical_history(current(request).account)


@router.post("/me/record/access-history/browse", response=list[ClinicalRead])
@paginate(PageNumberPagination, page_size=20)
def filter_access_history(
    request: HttpRequest, response: HttpResponse, payload: AccessHistoryFilter
) -> QuerySet[AccessLog]:
    response["Cache-Control"] = "no-store"
    return own_clinical_history(current(request).account, payload.purpose, days=payload.days)


@router.get("/me/record/profile", response=RecordProfile)
def read(request: HttpRequest, response: HttpResponse) -> RecordProfile:
    response["Cache-Control"] = "no-store"
    return RecordProfile.model_validate(record_profile.read(current(request).account))


@router.put("/me/record/profile", response={204: None})
def write(request: HttpRequest, response: HttpResponse, payload: RecordProfile) -> Status[None]:
    response["Cache-Control"] = "no-store"
    details = record_profile.Details(payload.goals, payload.background, payload.medications)
    record_profile.write(current(request).account, details)
    return Status(204, None)


@router.get("/me/record/profile/history", response=RecordProfileHistory)
def profile_history(
    request: HttpRequest, response: HttpResponse, page: Page = 1
) -> RecordProfileHistory:
    response["Cache-Control"] = "no-store"
    items, count = record_profile.history(current(request).account, page)
    return RecordProfileHistory(items=items, count=count)
