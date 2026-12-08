from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field

from core import workshop_agenda
from core.auth import current

router = Router()


class StageIn(Schema):
    kind: workshop_agenda.Kind
    minutes_after_start: Annotated[int, Field(strict=True, ge=0)]


class AgendaIn(Schema):
    stages: Annotated[list[StageIn], Field(max_length=8)]


class ScheduledStage(StageIn):
    start_at: datetime


@router.get("/therapist/workshops/{identity}/agenda", response=list[ScheduledStage])
def own(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> list[workshop_agenda.Scheduled]:
    response["Cache-Control"] = "no-store"
    return workshop_agenda.organizer(current(request).account, identity)


@router.put("/therapist/workshops/{identity}/agenda", response={204: None})
def write(request: HttpRequest, identity: UUID, payload: AgendaIn) -> Status[None]:
    stages = [
        workshop_agenda.Stage(kind=row.kind, minutes_after_start=row.minutes_after_start)
        for row in payload.stages
    ]
    workshop_agenda.set_stages(current(request).account, identity, stages)
    return Status(204, None)


@router.get("/workshops/{identity}/agenda", response=list[ScheduledStage])
def attendee(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> list[workshop_agenda.Scheduled]:
    response["Cache-Control"] = "no-store"
    return workshop_agenda.attendee(current(request).account, identity)


@router.get("/workshops/{identity}/agenda/calendar")
def calendar(
    request: HttpRequest, identity: UUID, minutes_before: Annotated[int, Field(ge=0, le=120)] = 30
) -> HttpResponse:
    contents = workshop_agenda.calendar(current(request).account, identity, minutes_before)
    response = HttpResponse(contents, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = 'attachment; filename="workshop-stages.ics"'
    return response
