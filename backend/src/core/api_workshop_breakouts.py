from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import StringConstraints

from core import workshop_breakouts
from core.auth import current

router = Router()


class Brief(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


@router.get("/workshops/{identity}/breakout-exercise", response=Brief)
def attendee(request: HttpRequest, response: HttpResponse, identity: UUID) -> Brief:
    response["Cache-Control"] = "no-store"
    return Brief(text=workshop_breakouts.attendee(current(request).account, identity))


@router.get("/therapist/workshops/{identity}/breakout-exercise", response=Brief)
def organizer(request: HttpRequest, response: HttpResponse, identity: UUID) -> Brief:
    response["Cache-Control"] = "no-store"
    return Brief(text=workshop_breakouts.organizer(current(request).account, identity))


@router.put("/therapist/workshops/{identity}/breakout-exercise", response={204: None})
def update(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: Brief
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    workshop_breakouts.update(current(request).account, identity, payload.text)
    return Status(204, None)
