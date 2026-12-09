from datetime import date, datetime, time
from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import StringConstraints

from core import centre_training
from core.api_calendar_files import calendar_attachment
from core.auth import current

router = Router()


class Answers(Schema):
    edition: Annotated[str, StringConstraints(max_length=32)]
    answers: centre_training.Answers


class Completion(Schema):
    module: centre_training.Module
    edition: str
    completed_at: datetime


class Result(Schema):
    score: int
    total: int
    completed_at: datetime | None


class Record(Schema):
    modules: list[Completion]
    completed_at: datetime


class Refresher(Schema):
    day: date
    at: Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


@router.get("/me/child-centre-training", response=list[Completion])
def completions(request: HttpRequest, response: HttpResponse) -> list[centre_training.Completion]:
    response["Cache-Control"] = "no-store"
    return centre_training.completions(current(request).account)


@router.get("/me/child-centre-training/record", response=Record)
def completion_record(request: HttpRequest, response: HttpResponse) -> centre_training.Record:
    response["Cache-Control"] = "no-store"
    return centre_training.completion_record(current(request).account)


@router.post("/me/child-centre-training/record/reminder")
def refresher_reminder(request: HttpRequest, payload: Refresher) -> HttpResponse:
    contents = centre_training.refresher(
        current(request).account, payload.day, time.fromisoformat(payload.at)
    )
    return calendar_attachment(contents, "reminder.ics")


@router.post("/me/child-centre-training/{module}", response=Result)
def check(
    request: HttpRequest, response: HttpResponse, module: centre_training.Module, payload: Answers
) -> centre_training.Result:
    response["Cache-Control"] = "no-store"
    return centre_training.check(current(request).account, module, payload.edition, payload.answers)


@router.delete("/me/child-centre-training/{module}", response={204: None})
def clear(
    request: HttpRequest, response: HttpResponse, module: centre_training.Module
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    centre_training.clear(current(request).account, module)
    return Status(204, None)
