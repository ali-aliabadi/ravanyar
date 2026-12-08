from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import StringConstraints

from core import workshop_breakouts
from core.auth import current

router = Router()


class Brief(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class RoundOut(Schema):
    ends_at: datetime | None
    can_start: bool


class RoundIn(Schema):
    minutes: Literal[5, 10, 15, 20]


@router.get("/workshops/{identity}/breakout-round", response=RoundOut)
def attendee_round(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_breakouts.Round:
    response["Cache-Control"] = "no-store"
    return workshop_breakouts.attendee_round(current(request).account, identity)


@router.get("/therapist/workshops/{identity}/breakout-round", response=RoundOut)
def organizer_round(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_breakouts.Round:
    response["Cache-Control"] = "no-store"
    return workshop_breakouts.organizer_round(current(request).account, identity)


@router.post("/therapist/workshops/{identity}/breakout-round", response={204: None})
def start_round(request: HttpRequest, identity: UUID, payload: RoundIn) -> Status[None]:
    workshop_breakouts.start_round(current(request).account, identity, payload.minutes)
    return Status(204, None)


@router.delete("/therapist/workshops/{identity}/breakout-round", response={204: None})
def stop_round(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_breakouts.stop_round(current(request).account, identity)
    return Status(204, None)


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
