from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StrictBool, StringConstraints, model_validator

from core import (
    workshop_attendance,
    workshop_feedback,
    workshop_registration,
    workshop_roster,
    workshops,
    zarinpal,
)
from core.auth import current
from core.models import (
    Delivery,
    StudyCase,
    Workshop,
    WorkshopAudience,
    WorkshopReading,
    WorkshopRegistration,
)

router = Router()


class WorkshopIn(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    objectives: (
        Annotated[
            list[
                Annotated[
                    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)
                ]
            ],
            Field(max_length=6),
        ]
        | None
    ) = None
    delivery: Delivery
    audience: WorkshopAudience | None = None
    start_at: AwareDatetime
    end_at: AwareDatetime
    capacity: Annotated[int, Field(strict=True, ge=1, le=10000)]
    group_size: Annotated[int, Field(strict=True, ge=2, le=8)] | None = None
    price_rial: Annotated[int, Field(strict=True, ge=zarinpal.MIN_AMOUNT, le=10**12)] | None = None

    @model_validator(mode="after")
    def group_fits_capacity(self) -> "WorkshopIn":
        if self.group_size is not None and self.group_size > self.capacity:
            raise ValueError("Group size must fit the workshop capacity")
        return self


class WorkshopId(Schema):
    id: UUID


class WorkshopListing(WorkshopIn, WorkshopId):
    objectives: list[str]
    audience: WorkshopAudience
    study_case: StudyCase | None
    research_reading: WorkshopReading | None

    @staticmethod
    def resolve_study_case(row: Workshop) -> str | None:
        return row.study_case or None

    @staticmethod
    def resolve_research_reading(row: Workshop) -> str | None:
        return row.research_reading or None


class WorkshopOut(WorkshopListing):
    organizer_name: str
    registered: bool
    seats_remaining: int
    published_at: str
    checkout_on_hold: bool
    live_checkout_available: bool = False
    demo_checkout_available: bool = False

    @staticmethod
    def resolve_live_checkout_available(row: Workshop) -> bool:
        return row.price_rial is not None and zarinpal.workshop_mode() == zarinpal.Mode.LIVE

    @staticmethod
    def resolve_published_at(row: Workshop) -> str:
        # The checkout binds to the exact publication, including microseconds.
        assert row.published_at is not None
        return row.published_at.isoformat()

    @staticmethod
    def resolve_organizer_name(row: Workshop) -> str:
        return row.organizer.therapist_profile.display_name


class OwnWorkshop(WorkshopListing):
    published_at: datetime | None


class StudyCaseChoice(Schema):
    case: StudyCase | None


class ReadingChoice(Schema):
    reading: WorkshopReading | None


class WorkshopReminderOut(Schema):
    starts_at: datetime | None


class RegistrationOut(Schema):
    workshop_id: UUID
    title: str
    delivery: Delivery
    start_at: datetime
    end_at: datetime
    status: workshop_registration.State
    attended_at: datetime | None
    participation_version: str
    participation_at: datetime | None
    group_number: int | None
    price_rial: int | None
    study_case: StudyCase | None
    research_reading: WorkshopReading | None

    @staticmethod
    def resolve_price_rial(row: WorkshopRegistration) -> int | None:
        return row.workshop.price_rial

    @staticmethod
    def resolve_study_case(row: WorkshopRegistration) -> str | None:
        if workshop_registration.state(row) != workshop_registration.State.RESERVED:
            return None
        return row.workshop.study_case or None

    @staticmethod
    def resolve_research_reading(row: WorkshopRegistration) -> str | None:
        if workshop_registration.state(row) != workshop_registration.State.RESERVED:
            return None
        return row.workshop.research_reading or None

    @staticmethod
    def resolve_title(row: WorkshopRegistration) -> str:
        return row.workshop.title

    @staticmethod
    def resolve_delivery(row: WorkshopRegistration) -> str:
        return row.workshop.delivery

    @staticmethod
    def resolve_start_at(row: WorkshopRegistration) -> datetime:
        return row.workshop.start_at

    @staticmethod
    def resolve_end_at(row: WorkshopRegistration) -> datetime:
        return row.workshop.end_at

    @staticmethod
    def resolve_status(row: WorkshopRegistration) -> workshop_registration.State:
        return workshop_registration.state(row)

    @staticmethod
    def resolve_group_number(row: WorkshopRegistration) -> int | None:
        return (
            row.group_number
            if workshop_registration.state(row) == workshop_registration.State.RESERVED
            else None
        )


class Instructions(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class Handout(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]


class HandoutWithDeadline(Handout):
    due_on: date | None = None


class RosterAliasIn(Schema):
    display_name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^\r\n]+$"
        ),
    ]
    version: Annotated[str, StringConstraints(max_length=32)]


class RosterConsent(Schema):
    can_share: bool
    display_name: str | None
    shared_at: datetime | None
    notice_version: str


class RosterName(Schema):
    display_name: str


class RosterPage(Schema):
    items: list[RosterName]
    count: int


class HandoutFollowUpOut(Schema):
    text: str
    revision: str | None
    completed: bool
    due_on: date | None = None


class CompleteHandout(Schema):
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    completed: StrictBool


class ParticipationIn(Schema):
    version: Annotated[str, StringConstraints(max_length=32)] | None = None


class ParticipationRules(Schema):
    version: str
    text: str


class AttendanceCode(Schema):
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Fa-f0-9]{16}$")]


class FeedbackIn(Schema):
    score: Annotated[int, Field(strict=True, ge=1, le=5)]


class FeedbackOut(Schema):
    score: int | None


@router.get("/workshops/{identity}/feedback", response=FeedbackOut)
def read_feedback(request: HttpRequest, response: HttpResponse, identity: UUID) -> FeedbackOut:
    response["Cache-Control"] = "no-store"
    return FeedbackOut(score=workshop_feedback.read(current(request).account, identity))


@router.put("/workshops/{identity}/feedback", response={204: None})
def save_feedback(request: HttpRequest, identity: UUID, payload: FeedbackIn) -> Status[None]:
    workshop_feedback.set_score(current(request).account, identity, payload.score)
    return Status(204, None)


@router.delete("/workshops/{identity}/feedback", response={204: None})
def remove_feedback(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_feedback.set_score(current(request).account, identity, None)
    return Status(204, None)


@router.get(
    "/workshops/{identity}/attendance-certificate", response=workshop_attendance.Certificate
)
def attendance_certificate(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_attendance.Certificate:
    response["Cache-Control"] = "no-store"
    return workshop_attendance.certificate(current(request).account, identity)


@router.get("/workshops", response=list[WorkshopOut])
@paginate(PageNumberPagination, page_size=20)
def browse(
    request: HttpRequest,
    response: HttpResponse,
    audience: WorkshopAudience | None = None,
    study_only: bool = False,
    reading_only: bool = False,
) -> QuerySet[Workshop]:
    response["Cache-Control"] = "no-store"
    return workshops.public_rows(
        current(request).account, audience, study_only=study_only, reading_only=reading_only
    )


@router.get("/me/workshop-reminder", response=WorkshopReminderOut)
def workshop_reminder(request: HttpRequest, response: HttpResponse) -> WorkshopReminderOut:
    response["Cache-Control"] = "no-store"
    return WorkshopReminderOut(starts_at=workshop_registration.next_start(current(request).account))


@router.get("/me/workshop-registrations", response=list[RegistrationOut])
@paginate(PageNumberPagination, page_size=20)
def registration_history(
    request: HttpRequest,
    response: HttpResponse,
    view: workshop_registration.HistoryView | None = None,
) -> QuerySet[WorkshopRegistration]:
    response["Cache-Control"] = "no-store"
    return workshop_registration.history(current(request).account, view)


@router.get("/me/workshop-registrations/{identity}/roster-alias", response=RosterConsent)
def roster_consent(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_roster.Consent:
    response["Cache-Control"] = "no-store"
    return workshop_roster.consent(current(request).account, identity)


@router.put("/me/workshop-registrations/{identity}/roster-alias", response={204: None})
def share_roster_alias(
    request: HttpRequest, identity: UUID, payload: RosterAliasIn
) -> Status[None]:
    workshop_roster.share(current(request).account, identity, payload.version, payload.display_name)
    return Status(204, None)


@router.delete("/me/workshop-registrations/{identity}/roster-alias", response={204: None})
def withdraw_roster_alias(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_roster.withdraw(current(request).account, identity)
    return Status(204, None)


@router.get("/therapist/workshops/{identity}/consented-roster", response=RosterPage)
def consented_roster(
    request: HttpRequest,
    response: HttpResponse,
    identity: UUID,
    page: Annotated[int, Field(ge=1)] = 1,
) -> RosterPage:
    response["Cache-Control"] = "no-store"
    items, count = workshop_roster.names(current(request).account, identity, page)
    return RosterPage(items=[RosterName(display_name=name) for name in items], count=count)


@router.get("/workshops/{identity}/calendar")
def calendar(
    request: HttpRequest, identity: UUID, minutes_before: Annotated[int, Field(ge=0, le=120)] = 30
) -> HttpResponse:
    contents = workshop_registration.calendar(current(request).account, identity, minutes_before)
    response = HttpResponse(contents, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = 'attachment; filename="workshop.ics"'
    return response


@router.post("/workshops/{identity}/registration", response={204: None})
def reserve(
    request: HttpRequest, identity: UUID, payload: ParticipationIn | None = None
) -> Status[None]:
    workshop_registration.reserve(
        current(request).account, identity, payload.version if payload else None
    )
    return Status(204, None)


@router.get("/workshops/participation-rules", response=ParticipationRules)
def participation_rules(request: HttpRequest, response: HttpResponse) -> ParticipationRules:
    response["Cache-Control"] = "no-store"
    version, rules = workshop_registration.participation_rules(current(request).account)
    return ParticipationRules(version=version, text=rules)


@router.delete("/workshops/{identity}/registration", response={204: None})
def cancel(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_registration.cancel(current(request).account, identity)
    return Status(204, None)


@router.get("/workshops/{identity}/instructions", response=Instructions)
def attendee_instructions(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> Instructions:
    response["Cache-Control"] = "no-store"
    return Instructions(text=workshops.attendee_instructions(current(request).account, identity))


@router.get("/therapist/workshops/{identity}/instructions", response=Instructions)
def own_instructions(request: HttpRequest, response: HttpResponse, identity: UUID) -> Instructions:
    response["Cache-Control"] = "no-store"
    return Instructions(text=workshops.own_instructions(current(request).account, identity))


@router.put("/therapist/workshops/{identity}/instructions", response={204: None})
def write_instructions(request: HttpRequest, identity: UUID, payload: Instructions) -> Status[None]:
    workshops.write_instructions(current(request).account, identity, payload.text)
    return Status(204, None)


@router.get("/workshops/{identity}/handout", response=Handout)
def attendee_handout(request: HttpRequest, response: HttpResponse, identity: UUID) -> Handout:
    response["Cache-Control"] = "no-store"
    return Handout(text=workshops.attendee_handout(current(request).account, identity))


@router.get(
    "/workshops/{identity}/handout/follow-up", response=HandoutFollowUpOut, exclude_defaults=True
)
def follow_up(
    request: HttpRequest, identity: UUID, response: HttpResponse
) -> workshops.HandoutFollowUp:
    response["Cache-Control"] = "no-store"
    return workshops.attendee_follow_up(current(request).account, identity)


@router.put("/workshops/{identity}/handout/follow-up", response={204: None})
def complete_handout(
    request: HttpRequest, identity: UUID, payload: CompleteHandout
) -> Status[None]:
    workshops.complete_handout(
        current(request).account, identity, payload.revision, payload.completed
    )
    return Status(204, None)


@router.get(
    "/therapist/workshops/{identity}/handout", response=HandoutWithDeadline, exclude_defaults=True
)
def own_handout(request: HttpRequest, response: HttpResponse, identity: UUID) -> workshops.Handout:
    response["Cache-Control"] = "no-store"
    return workshops.own_handout(current(request).account, identity)


@router.put("/therapist/workshops/{identity}/handout", response={204: None})
def write_handout(
    request: HttpRequest, identity: UUID, payload: HandoutWithDeadline
) -> Status[None]:
    workshops.write_handout(
        current(request).account,
        identity,
        payload.text,
        due_on=payload.due_on,
        update_due="due_on" in payload.model_fields_set,
    )
    return Status(204, None)


@router.post("/workshops/{identity}/attendance-code", response=AttendanceCode)
def attendance_code(request: HttpRequest, response: HttpResponse, identity: UUID) -> AttendanceCode:
    response["Cache-Control"] = "no-store"
    return AttendanceCode(code=workshop_attendance.issue(current(request).account, identity))


@router.post("/therapist/workshops/{identity}/attendance", response={204: None})
def confirm_attendance(
    request: HttpRequest, identity: UUID, payload: AttendanceCode
) -> Status[None]:
    workshop_attendance.mark(current(request).account, identity, payload.code.upper())
    return Status(204, None)


@router.get("/therapist/workshops", response=list[OwnWorkshop])
@paginate(PageNumberPagination, page_size=20)
def owned(request: HttpRequest, response: HttpResponse) -> QuerySet[Workshop]:
    response["Cache-Control"] = "no-store"
    return workshops.owner_rows(current(request).account)


@router.post("/therapist/workshops", response={201: WorkshopId})
def create(request: HttpRequest, payload: WorkshopIn) -> Status[WorkshopId]:
    identity = workshops.save(current(request).account, workshops.Details(**payload.model_dump()))
    return Status(201, WorkshopId(id=identity))


@router.put("/therapist/workshops/{identity}", response={204: None})
def edit(request: HttpRequest, identity: UUID, payload: WorkshopIn) -> Status[None]:
    workshops.save(
        current(request).account,
        workshops.Details(**payload.model_dump()),
        identity,
        keep_price="price_rial" not in payload.model_fields_set,
    )
    return Status(204, None)


@router.post("/therapist/workshops/{identity}/publish", response={204: None})
def publish(request: HttpRequest, identity: UUID) -> Status[None]:
    workshops.publish(current(request).account, identity)
    return Status(204, None)


@router.put("/therapist/workshops/{identity}/study-case", response={204: None})
def set_study_case(request: HttpRequest, identity: UUID, payload: StudyCaseChoice) -> Status[None]:
    workshops.set_academic_material(current(request).account, identity, "study_case", payload.case)
    return Status(204, None)


@router.put("/therapist/workshops/{identity}/reading", response={204: None})
def set_reading(request: HttpRequest, identity: UUID, payload: ReadingChoice) -> Status[None]:
    workshops.set_academic_material(
        current(request).account, identity, "research_reading", payload.reading
    )
    return Status(204, None)


@router.delete("/therapist/workshops/{identity}/publish", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    workshops.withdraw(current(request).account, identity)
    return Status(204, None)
