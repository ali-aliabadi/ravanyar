from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import StringConstraints

from core import workplace_programs
from core.auth import current
from core.models import WorkplaceProgram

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


@router.post("/workplace-programs/open", response=Overview)
def open_program(
    request: HttpRequest, response: HttpResponse, payload: InviteCode
) -> WorkplaceProgram:
    response["Cache-Control"] = "no-store"
    return workplace_programs.open_program(current(request).account, payload.code)
