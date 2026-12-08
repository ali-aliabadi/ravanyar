from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import AwareDatetime, Field, StringConstraints

from core import workshops
from core.auth import current
from core.models import Delivery, Workshop

router = Router()


class WorkshopIn(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    delivery: Delivery
    start_at: AwareDatetime
    end_at: AwareDatetime
    capacity: Annotated[int, Field(strict=True, ge=1, le=10000)]


class WorkshopId(Schema):
    id: UUID


class WorkshopOut(WorkshopIn, WorkshopId):
    organizer_name: str

    @staticmethod
    def resolve_organizer_name(row: Workshop) -> str:
        return row.organizer.therapist_profile.display_name


class OwnWorkshop(WorkshopIn, WorkshopId):
    published_at: datetime | None


@router.get("/workshops", response=list[WorkshopOut])
@paginate(PageNumberPagination, page_size=20)
def browse(request: HttpRequest) -> QuerySet[Workshop]:
    return workshops.public_rows(current(request).account)


@router.get("/therapist/workshops", response=list[OwnWorkshop])
@paginate(PageNumberPagination, page_size=20)
def owned(request: HttpRequest, response: HttpResponse) -> QuerySet[Workshop]:
    response["Cache-Control"] = "no-store"
    return workshops.owner_rows(current(request).account)


@router.post("/therapist/workshops", response={201: WorkshopId})
def create(request: HttpRequest, payload: WorkshopIn) -> Status[WorkshopId]:
    identity = workshops.save(current(request).account, workshops.Details(**payload.model_dump()))
    return Status(201, WorkshopId(id=identity))


@router.put("/therapist/workshops/{identity}", response={204: None})
def edit(request: HttpRequest, identity: UUID, payload: WorkshopIn) -> Status[None]:
    workshops.save(current(request).account, workshops.Details(**payload.model_dump()), identity)
    return Status(204, None)


@router.post("/therapist/workshops/{identity}/publish", response={204: None})
def publish(request: HttpRequest, identity: UUID) -> Status[None]:
    workshops.publish(current(request).account, identity)
    return Status(204, None)


@router.delete("/therapist/workshops/{identity}/publish", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    workshops.withdraw(current(request).account, identity)
    return Status(204, None)
