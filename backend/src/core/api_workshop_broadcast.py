from datetime import datetime
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field

from core import workshop_broadcast
from core.auth import bearer, current
from core.models import Role
from core.verification import require_role

router = Router()


class Notice(Schema):
    version: str
    text: str


class Acknowledgement(Schema):
    version: str = Field(max_length=32)


class Grant(Schema):
    token: str
    closes_at: datetime


@router.get("/therapist/workshops/broadcast/notice", response=Notice)
def notice(request: HttpRequest) -> Notice:
    require_role(current(request).account, Role.THERAPIST)
    return Notice(version=workshop_broadcast.VERSION, text=workshop_broadcast.NOTICE)


@router.post("/therapist/workshops/{identity}/broadcast", response=Grant)
def start(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: Acknowledgement
) -> Grant:
    response["Cache-Control"] = "no-store"
    return Grant.model_validate(
        workshop_broadcast.start(current(request).account, identity, payload.version)
    )


@router.post("/workshops/{identity}/watch", response=Grant)
def watch(request: HttpRequest, response: HttpResponse, identity: UUID) -> Grant:
    response["Cache-Control"] = "no-store"
    return Grant.model_validate(workshop_broadcast.watch(current(request).account, identity))


@router.delete("/therapist/workshops/{identity}/broadcast", response={204: None}, auth=bearer)
def end(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_broadcast.finish(current(request).account, identity)
    return Status(204, None)
