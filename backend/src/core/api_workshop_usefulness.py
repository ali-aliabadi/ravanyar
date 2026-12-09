from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StrictBool

from core import workshop_usefulness
from core.auth import current

router = Router()


class AnswerIn(Schema):
    version: Annotated[str, Field(min_length=1, max_length=32)]
    helpful: StrictBool


class ReportOut(Schema):
    band: workshop_usefulness.Band


@router.get("/workshops/{identity}/usefulness", response=workshop_usefulness.State)
def state(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_usefulness.State:
    response["Cache-Control"] = "no-store"
    return workshop_usefulness.state(current(request).account, identity)


@router.post("/workshops/{identity}/usefulness", response={204: None})
def submit(request: HttpRequest, identity: UUID, payload: AnswerIn) -> Status[None]:
    workshop_usefulness.submit(current(request).account, identity, payload.version, payload.helpful)
    return Status(204, None)


@router.get("/therapist/workshops/{identity}/usefulness", response=ReportOut)
def report(request: HttpRequest, response: HttpResponse, identity: UUID) -> ReportOut:
    response["Cache-Control"] = "no-store"
    return ReportOut(band=workshop_usefulness.report(current(request).account, identity))
