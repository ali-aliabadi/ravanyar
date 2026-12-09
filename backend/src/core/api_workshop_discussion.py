from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import StringConstraints

from core import workshop_discussion, workshop_turn_queue, workshops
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


class Recap(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


@router.get("/workshops/{identity}/discussion-recap", response=Recap)
def attendee_recap(request: HttpRequest, response: HttpResponse, identity: UUID) -> Recap:
    response["Cache-Control"] = "no-store"
    return Recap(text=workshops.attendee_recap(current(request).account, identity))


@router.get("/therapist/workshops/{identity}/discussion-recap", response=Recap)
def own_recap(request: HttpRequest, response: HttpResponse, identity: UUID) -> Recap:
    response["Cache-Control"] = "no-store"
    return Recap(text=workshops.own_recap(current(request).account, identity))


@router.put("/therapist/workshops/{identity}/discussion-recap", response={204: None})
def write_recap(request: HttpRequest, identity: UUID, payload: Recap) -> Status[None]:
    workshops.write_recap(current(request).account, identity, payload.text)
    return Status(204, None)


class TurnIn(Schema):
    version: Annotated[str, StringConstraints(max_length=32)]


class OwnTurn(TurnIn):
    state: workshop_turn_queue.TurnState


class TurnQueue(Schema):
    waiting: UUID | None
    called: UUID | None


@router.get("/workshops/{identity}/discussion-turn", response=OwnTurn)
def turn(request: HttpRequest, response: HttpResponse, identity: UUID) -> OwnTurn:
    response["Cache-Control"] = "no-store"
    state = workshop_turn_queue.status(current(request).account, identity)
    return OwnTurn(state=state, version=workshop_turn_queue.VERSION)


@router.put("/workshops/{identity}/discussion-turn", response={204: None})
def request_turn(request: HttpRequest, identity: UUID, payload: TurnIn) -> Status[None]:
    workshop_turn_queue.request_turn(current(request).account, identity, payload.version)
    return Status(204, None)


@router.delete("/workshops/{identity}/discussion-turn", response={204: None})
def withdraw_turn(request: HttpRequest, identity: UUID) -> Status[None]:
    workshop_turn_queue.withdraw_turn(current(request).account, identity)
    return Status(204, None)


@router.get("/therapist/workshops/{identity}/discussion-turns", response=TurnQueue)
def turns(request: HttpRequest, response: HttpResponse, identity: UUID) -> TurnQueue:
    response["Cache-Control"] = "no-store"
    queue = workshop_turn_queue.view(current(request).account, identity)
    return TurnQueue.model_validate(queue)


@router.put("/therapist/workshops/{identity}/discussion-turns/{ticket}", response={204: None})
def call(request: HttpRequest, identity: UUID, ticket: UUID) -> Status[None]:
    workshop_turn_queue.call(current(request).account, identity, ticket)
    return Status(204, None)


@router.delete("/therapist/workshops/{identity}/discussion-turns/{ticket}", response={204: None})
def complete(request: HttpRequest, identity: UUID, ticket: UUID) -> Status[None]:
    workshop_turn_queue.complete(current(request).account, identity, ticket)
    return Status(204, None)
