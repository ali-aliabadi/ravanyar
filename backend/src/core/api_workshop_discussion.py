from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import StringConstraints

from core import workshop_discussion
from core.auth import current

router = Router()


class DiscussionChoice(Schema):
    can_share: bool
    topic: workshop_discussion.Topic | None
    shared_at: datetime | None
    version: str


class TopicIn(Schema):
    topic: workshop_discussion.Topic
    version: Annotated[str, StringConstraints(max_length=32)]


class Topics(Schema):
    topics: list[workshop_discussion.Topic]


@router.get("/workshops/{identity}/discussion", response=DiscussionChoice)
def choice(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> workshop_discussion.Choice:
    response["Cache-Control"] = "no-store"
    return workshop_discussion.choice(current(request).account, identity)


@router.put("/workshops/{identity}/discussion", response={204: None})
def share(request: HttpRequest, identity: UUID, payload: TopicIn) -> Status[None]:
    workshop_discussion.share(current(request).account, identity, payload.version, payload.topic)
    return Status(204, None)


@router.delete("/workshops/{identity}/discussion", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_discussion.withdraw(current(request).account, identity)
    return Status(204, None)


@router.get("/therapist/workshops/{identity}/discussion", response=Topics)
def topics(request: HttpRequest, response: HttpResponse, identity: UUID) -> Topics:
    response["Cache-Control"] = "no-store"
    return Topics(topics=workshop_discussion.topics(current(request).account, identity))
