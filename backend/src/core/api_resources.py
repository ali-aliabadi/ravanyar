from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StrictBool, model_validator

from core import reading_progress, resources
from core.auth import current
from core.reading_progress import Feedback
from core.resources import Resource, ResourceId, Topic

router = Router()


class Topics(Schema):
    topics: Annotated[list[Topic], Field(max_length=len(Topic))]


class Progress(Schema):
    items: dict[ResourceId, Feedback | None]


class ProgressChange(Schema):
    complete: StrictBool
    feedback: Feedback | None = None

    @model_validator(mode="after")
    def has_completed(self) -> "ProgressChange":
        if not self.complete and self.feedback is not None:
            raise ValueError("Feedback requires a saved reading mark")
        return self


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


@router.get("/me/explore-progress", response=Progress)
def progress(request: HttpRequest, response: HttpResponse) -> Progress:
    response["Cache-Control"] = "no-store"
    return Progress(items=reading_progress.get(current(request).account))


@router.put("/me/explore-progress/{resource_id}", response={204: None})
def set_progress(
    request: HttpRequest, response: HttpResponse, resource_id: ResourceId, payload: ProgressChange
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    reading_progress.update(
        current(request).account, resource_id, payload.complete, payload.feedback
    )
    return Status(204, None)
