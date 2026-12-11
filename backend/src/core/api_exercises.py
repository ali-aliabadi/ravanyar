from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StrictBool, StringConstraints, model_validator

from core import exercises
from core.api_calendar_files import ReminderIn, calendar_attachment
from core.auth import current
from core.resources import Resource, ResourceId

router = Router()
Page = Annotated[int, Field(ge=1)]


class SessionOut(Schema):
    booking_id: UUID
    start_at: datetime


class ExerciseId(Schema):
    id: UUID


class ExerciseOut(ExerciseId):
    session_at: datetime
    text: str
    complete: bool
    resource: Resource | None
    due_on: date | None
    overdue: bool


class ExercisePage(Schema):
    items: list[ExerciseOut]
    count: int


class TherapistExerciseOut(ExerciseOut):
    series_id: UUID | None


class TherapistExercisePage(Schema):
    items: list[TherapistExerciseOut]
    count: int


class AssignedResource(ExerciseId):
    resource: Resource
    complete: bool


class AssignedResourcePage(Schema):
    items: list[AssignedResource]
    count: int


class AssignIn(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    resource_id: ResourceId | None = None
    due_on: date | None = None
    repeat_days: Annotated[int, Field(strict=True, ge=1, le=exercises.MAX_REPEAT_DAYS)] = 1
    repeat_weeks: Annotated[int, Field(strict=True, ge=1, le=exercises.MAX_REPEAT_WEEKS)] = 1

    @model_validator(mode="after")
    def has_content(self) -> "AssignIn":
        if not self.text and self.resource_id is None:
            raise ValueError("An instruction or catalog resource is required")
        return self


class CompletionIn(Schema):
    complete: StrictBool


@router.get("/therapist/exercises/sessions", response=list[SessionOut])
def sessions(
    request: HttpRequest, response: HttpResponse, booking_id: UUID | None = None
) -> list[SessionOut]:
    response["Cache-Control"] = "no-store"
    therapist = current(request).account
    bookings = (
        [exercises.finished_session(therapist, booking_id)]
        if booking_id is not None
        else exercises.recent_sessions(therapist)
    )
    return [
        SessionOut(booking_id=booking.pk, start_at=booking.slot.start_at) for booking in bookings
    ]


@router.post("/therapist/exercises/{booking_id}", response={201: ExerciseId})
def assign(request: HttpRequest, booking_id: UUID, payload: AssignIn) -> Status[ExerciseId]:
    assigned = exercises.assign(
        current(request).account,
        booking_id,
        payload.text,
        payload.resource_id,
        payload.due_on,
        repeat_days=payload.repeat_days,
        repeat_weeks=payload.repeat_weeks,
    )
    return Status(201, ExerciseId(id=assigned))


@router.get("/therapist/exercises/{booking_id}", response=TherapistExercisePage)
def assigned(
    request: HttpRequest, response: HttpResponse, booking_id: UUID, page: Page = 1
) -> TherapistExercisePage:
    response["Cache-Control"] = "no-store"
    items, count = exercises.therapist_page(current(request).account, booking_id, page)
    return TherapistExercisePage(
        items=[TherapistExerciseOut.model_validate(item) for item in items], count=count
    )


@router.delete("/therapist/exercises/{booking_id}/series/{series_id}", response={204: None})
def stop_series(request: HttpRequest, booking_id: UUID, series_id: UUID) -> Status[None]:
    exercises.stop_series(current(request).account, booking_id, series_id)
    return Status(204, None)


@router.delete("/therapist/exercises/{booking_id}/{entry_id}", response={204: None})
def withdraw(request: HttpRequest, booking_id: UUID, entry_id: UUID) -> Status[None]:
    exercises.withdraw(current(request).account, booking_id, entry_id)
    return Status(204, None)


@router.get("/me/exercises", response=ExercisePage)
def mine(request: HttpRequest, response: HttpResponse, page: Page = 1) -> ExercisePage:
    response["Cache-Control"] = "no-store"
    items, count = exercises.client_page(current(request).account, page)
    return ExercisePage(items=[ExerciseOut.model_validate(item) for item in items], count=count)


@router.get("/me/exercises/resources", response=AssignedResourcePage)
def assigned_resources(
    request: HttpRequest, response: HttpResponse, page: Page = 1
) -> AssignedResourcePage:
    response["Cache-Control"] = "no-store"
    items, count = exercises.client_resources(current(request).account, page)
    return AssignedResourcePage(
        items=[AssignedResource.model_validate(item) for item in items], count=count
    )


@router.get("/me/exercises/{entry_id}", response=ExerciseOut)
def own_exercise(request: HttpRequest, response: HttpResponse, entry_id: UUID) -> ExerciseOut:
    response["Cache-Control"] = "no-store"
    return ExerciseOut.model_validate(exercises.client_entry(current(request).account, entry_id))


@router.put("/me/exercises/{entry_id}", response={204: None})
def complete(request: HttpRequest, entry_id: UUID, payload: CompletionIn) -> Status[None]:
    exercises.set_completion(current(request).account, entry_id, payload.complete)
    return Status(204, None)


@router.post("/me/exercises/{entry_id}/calendar")
def reminder(request: HttpRequest, entry_id: UUID, payload: ReminderIn) -> HttpResponse:
    contents = exercises.reminder(
        current(request).account, entry_id, time.fromisoformat(payload.at), payload.minutes_before
    )
    return calendar_attachment(contents, "exercise-reminder.ics")
