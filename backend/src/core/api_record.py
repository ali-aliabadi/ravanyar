from datetime import datetime
from typing import Annotated

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import StringConstraints

from core import record_profile
from core.access import own_clinical_history
from core.auth import current
from core.models import AccessLog, Purpose, Review, TherapistProfile

router = Router()
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Background = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class RecordProfile(Schema):
    goals: ShortText
    background: Background
    medications: ShortText


class ClinicalRead(Schema):
    at: datetime
    purpose: Purpose
    therapist: str

    @staticmethod
    def resolve_therapist(row: AccessLog) -> str:
        profile: TherapistProfile | None = getattr(row.actor, "therapist_profile", None)
        if profile and row.actor.is_active and profile.status == Review.APPROVED:
            return profile.display_name
        return ""


@router.get("/me/record/access-history", response=list[ClinicalRead])
@paginate(PageNumberPagination, page_size=20)
def access_history(request: HttpRequest, response: HttpResponse) -> QuerySet[AccessLog]:
    response["Cache-Control"] = "no-store"
    return own_clinical_history(current(request).account)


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
