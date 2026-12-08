from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StringConstraints

from core import workplace_programs
from core.auth import current
from core.models import WorkplaceActivity, WorkplaceProgram

router = Router()


class Overview(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    overview: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)
    ]


class AdminProgram(Overview):
    id: UUID
    retired_at: datetime | None


class InviteCode(Schema):
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{32}$")]


class Activity(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    start_at: AwareDatetime
    end_at: AwareDatetime


class ActivityId(Schema):
    id: UUID


class ScheduledActivity(Activity, ActivityId):
    pass


class InvitedProgram(Overview):
    schedule: list[Activity] = Field(default_factory=list)


@router.get("/admin/workplace-programs", response=list[AdminProgram])
@paginate(PageNumberPagination, page_size=20)
def program_list(request: HttpRequest, response: HttpResponse) -> QuerySet[WorkplaceProgram]:
    response["Cache-Control"] = "no-store"
    return workplace_programs.list_programs(current(request).account)


@router.post("/admin/workplace-programs", response={201: workplace_programs.IssuedInvite})
def issue(
    request: HttpRequest, response: HttpResponse, payload: Overview
) -> Status[workplace_programs.IssuedInvite]:
    response["Cache-Control"] = "no-store"
    return Status(
        201, workplace_programs.issue(current(request).account, payload.title, payload.overview)
    )


@router.delete("/admin/workplace-programs/{identity}/invite", response={204: None})
def retire(request: HttpRequest, identity: UUID) -> Status[None]:
    workplace_programs.retire(current(request).account, identity)
    return Status(204, None)


@router.post("/workplace-programs/open", response=InvitedProgram, exclude_defaults=True)
def open_program(
    request: HttpRequest, response: HttpResponse, payload: InviteCode
) -> workplace_programs.OpenProgram:
    response["Cache-Control"] = "no-store"
    return workplace_programs.open_program(current(request).account, payload.code)


@router.post("/workplace-programs/calendar")
def calendar(request: HttpRequest, payload: InviteCode) -> HttpResponse:
    contents = workplace_programs.calendar(current(request).account, payload.code)
    response = HttpResponse(contents, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = 'attachment; filename="program.ics"'
    return response


@router.get("/admin/workplace-programs/{identity}/schedule", response=list[ScheduledActivity])
def schedule(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> QuerySet[WorkplaceActivity]:
    response["Cache-Control"] = "no-store"
    return workplace_programs.schedule(current(request).account, identity)


@router.post("/admin/workplace-programs/{identity}/schedule", response={201: ActivityId})
def add_activity(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: Activity
) -> Status[ActivityId]:
    response["Cache-Control"] = "no-store"
    activity = workplace_programs.add_activity(
        current(request).account, identity, payload.title, payload.start_at, payload.end_at
    )
    return Status(201, ActivityId(id=activity))


@router.delete("/admin/workplace-programs/{identity}/schedule/{activity_id}", response={204: None})
def remove_activity(
    request: HttpRequest, response: HttpResponse, identity: UUID, activity_id: UUID
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    workplace_programs.remove_activity(current(request).account, identity, activity_id)
    return Status(204, None)
