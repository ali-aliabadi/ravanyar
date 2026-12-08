from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import StringConstraints

from core import record_profile
from core.auth import current

router = Router()
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Background = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class RecordProfile(Schema):
    goals: ShortText
    background: Background
    medications: ShortText


@router.get("/me/record/profile", response=RecordProfile)
def read(request: HttpRequest, response: HttpResponse) -> RecordProfile:
    response["Cache-Control"] = "no-store"
    return RecordProfile.model_validate(record_profile.read(current(request).account))


@router.put("/me/record/profile", response={204: None})
def write(request: HttpRequest, response: HttpResponse, payload: RecordProfile) -> Status[None]:
    response["Cache-Control"] = "no-store"
    details = record_profile.Details(payload.goals, payload.background, payload.medications)
    record_profile.write(current(request).account, details)
    return Status(204, None)
