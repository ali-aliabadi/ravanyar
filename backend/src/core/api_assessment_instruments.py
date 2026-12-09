from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import HttpUrl, StrictBool, StringConstraints, model_validator

from core import assessment_instruments
from core.auth import current
from core.models import AssessmentInstrument
from core.models.assessment_instrument import AssessmentAgeGroup, AssessmentPurpose

router = Router()
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class ReferenceFields(Schema):
    name: Title
    edition: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    publisher: Title


class Registration(ReferenceFields):
    source_url: HttpUrl
    rights_reviewed: StrictBool
    purpose: AssessmentPurpose | None = None
    age_group: AssessmentAgeGroup | None = None

    @model_validator(mode="after")
    def reviewed_public_source(self) -> Self:
        url = self.source_url
        if url.scheme != "https" or url.username or url.password:
            raise ValueError("Use a public HTTPS source without embedded credentials")
        if not self.rights_reviewed:
            raise ValueError("Record the rights review before publishing this reference")
        return self


class ReferenceId(Schema):
    id: UUID


class Reference(ReferenceFields, ReferenceId):
    source_url: str
    reviewed_at: datetime
    purpose: AssessmentPurpose
    age_group: AssessmentAgeGroup


class EditorialReference(Reference):
    withdrawn_at: datetime | None


@router.get("/therapist/assessment-instruments", response=list[Reference])
@paginate(PageNumberPagination, page_size=20)
def catalog(
    request: HttpRequest,
    response: HttpResponse,
    purpose: AssessmentPurpose | None = None,
    age_group: AssessmentAgeGroup | None = None,
) -> QuerySet[AssessmentInstrument]:
    response["Cache-Control"] = "no-store"
    return assessment_instruments.available(
        current(request).account, purpose=purpose, age_group=age_group
    )


@router.get("/admin/assessment-instruments", response=list[EditorialReference])
@paginate(PageNumberPagination, page_size=20)
def editorial(request: HttpRequest, response: HttpResponse) -> QuerySet[AssessmentInstrument]:
    response["Cache-Control"] = "no-store"
    return assessment_instruments.editorial(current(request).account)


@router.post("/admin/assessment-instruments", response={201: ReferenceId})
def register(request: HttpRequest, payload: Registration) -> Status[ReferenceId]:
    identity = assessment_instruments.register(
        current(request).account,
        name=payload.name,
        edition=payload.edition,
        publisher=payload.publisher,
        source_url=str(payload.source_url),
        purpose=payload.purpose,
        age_group=payload.age_group,
    )
    return Status(201, ReferenceId(id=identity))


@router.delete("/admin/assessment-instruments/{identity}", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    assessment_instruments.withdraw(current(request).account, identity)
    return Status(204, None)
