from datetime import date, datetime
from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field

from core import planner_reminders
from core.api_calendar_files import ClockTime
from core.auth import current

router = Router()
PATH = "/me/planner/reminder"
Weekday = Annotated[int, Field(strict=True, ge=0, le=6)]


class PreferenceIn(Schema):
    at: ClockTime | None
    weekdays: Annotated[list[Weekday], Field(min_length=1, max_length=7)] | None = None


class ReminderOut(Schema):
    at: str | None
    server_now: datetime
    check_at: datetime | None
    due: bool
    weekdays: list[int] | None = None


class DismissIn(Schema):
    day: date


@router.get(PATH, response=ReminderOut, exclude_defaults=True)
def reminder(
    request: HttpRequest, response: HttpResponse, include_due: bool = False
) -> planner_reminders.Reminder:
    response["Cache-Control"] = "no-store"
    return planner_reminders.read(current(request).account, include_due=include_due)


@router.put(PATH, response={204: None})
def set_time(request: HttpRequest, payload: PreferenceIn) -> Status[None]:
    planner_reminders.set_schedule(
        current(request).account,
        payload.at,
        payload.weekdays,
        keep_weekdays="weekdays" not in payload.model_fields_set,
    )
    return Status(204, None)


@router.post(f"{PATH}/dismiss", response={204: None})
def dismiss(request: HttpRequest, payload: DismissIn) -> Status[None]:
    planner_reminders.dismiss(current(request).account, payload.day)
    return Status(204, None)
