from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field

from core import resources
from core.auth import current
from core.resources import Resource, Topic

router = Router()


class Topics(Schema):
    topics: Annotated[list[Topic], Field(max_length=len(Topic))]


@router.get("/resources", response=list[Resource])
def catalog(request: HttpRequest) -> list[Resource]:
    return list(resources.CATALOG.values())


@router.get("/me/explore-preferences", response=Topics)
def own_topics(request: HttpRequest, response: HttpResponse) -> Topics:
    response["Cache-Control"] = "no-store"
    return Topics(topics=resources.topics(current(request).account))


@router.put("/me/explore-preferences", response={204: None})
def set_topics(request: HttpRequest, response: HttpResponse, payload: Topics) -> Status[None]:
    response["Cache-Control"] = "no-store"
    resources.set_topics(current(request).account, payload.topics)
    return Status(204, None)
