from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import StringConstraints

from core import journal
from core.auth import current
from core.models import JournalEntry

router = Router()


class EntryIn(Schema):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class EntryDate(Schema):
    id: UUID
    created_at: datetime


class EntryOut(EntryDate):
    body: str


@router.get("/me/journal", response=list[EntryDate])
@paginate(PageNumberPagination, page_size=20)
def dates(request: HttpRequest, response: HttpResponse) -> QuerySet[JournalEntry]:
    response["Cache-Control"] = "no-store"
    return journal.list_dates(current(request).account)


@router.post("/me/journal", response={201: EntryDate})
def create(request: HttpRequest, response: HttpResponse, payload: EntryIn) -> Status[EntryDate]:
    response["Cache-Control"] = "no-store"
    entry = journal.create(current(request).account, payload.body)
    return Status(201, EntryDate.model_validate(entry, from_attributes=True))


@router.get("/me/journal/{entry_id}", response=EntryOut)
def detail(request: HttpRequest, response: HttpResponse, entry_id: UUID) -> EntryOut:
    response["Cache-Control"] = "no-store"
    entry, body = journal.read(current(request).account, entry_id)
    return EntryOut(id=entry.pk, created_at=entry.created_at, body=body)


@router.delete("/me/journal/{entry_id}", response={204: None})
def delete(request: HttpRequest, response: HttpResponse, entry_id: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    journal.delete(current(request).account, entry_id)
    return Status(204, None)
