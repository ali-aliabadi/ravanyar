from typing import Annotated

from django.http import HttpResponse
from ninja import Schema
from pydantic import Field, StringConstraints

ClockTime = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


class ReminderIn(Schema):
    at: ClockTime
    minutes_before: Annotated[int, Field(strict=True, ge=0, le=1440)]


def calendar_attachment(contents: str, filename: str) -> HttpResponse:
    response = HttpResponse(contents, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
