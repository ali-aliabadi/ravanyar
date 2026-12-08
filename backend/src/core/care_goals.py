"""SPEC-0037: therapist-authored goals in the client's clinical record."""

import json
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import NotRequired, TypedDict
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, QuerySet

from core.access import Grant, authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.exercises import booked_session, finished_session
from core.models import Account, CareGoal, CareGoalStateEvent, Purpose, Role
from core.planner_dates import validate_deadline
from core.verification import require_role


class State(StrEnum):
    ACTIVE = "active"
    REACHED = "reached"
    CLOSED = "closed"


class Payload(TypedDict):
    text: str
    state: State
    review_on: NotRequired[str]


@dataclass(frozen=True)
class Entry:
    id: UUID
    text: str
    state: State
    created_at: datetime
    updated_at: datetime
    review_on: date | None = None


@dataclass(frozen=True)
class StatusEvent:
    state: State
    occurred_at: datetime


def _location(goal: CareGoal) -> bytes:
    return aad("core_caregoal", "payload", goal.pk)


def _read(grant: Grant, owner: Account, goal: CareGoal) -> Payload:
    payload: Payload = json.loads(unseal(grant, owner, _location(goal), bytes(goal.payload_ct)))
    return payload


def _write(owner: Account, goal: CareGoal, payload: Payload) -> None:
    goal.payload_ct = seal(owner, _location(goal), json.dumps(payload, ensure_ascii=False).encode())


def _record_state(owner: Account, goal: CareGoal, state: State) -> None:
    event = CareGoalStateEvent(goal=goal)
    event.state_ct = seal(
        owner, aad("core_caregoalstateevent", "state", event.pk), state.value.encode()
    )
    event.save(force_insert=True)


@transaction.atomic
def create(therapist: Account, booking_id: UUID, text: str, review_on: date | None = None) -> UUID:
    booking = finished_session(therapist, booking_id)
    locked = set(
        Account.objects.select_for_update()
        .filter(pk__in=(therapist.pk, booking.client_id), is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if len(locked) != 2:
        raise NotFoundError
    booking = finished_session(therapist, booking_id)
    validate_deadline(review_on)
    goal = CareGoal(booking=booking)
    payload: Payload = {"text": text, "state": State.ACTIVE}
    if review_on is not None:
        payload["review_on"] = review_on.isoformat()
    _write(booking.client, goal, payload)
    goal.save(force_insert=True)
    _record_state(booking.client, goal, State.ACTIVE)
    return goal.pk


def _page(
    actor: Account, owner: Account, goals: QuerySet[CareGoal], number: int, booking_id: UUID | None
) -> tuple[list[Entry], int]:
    pages = Paginator(goals.order_by("-created_at", "-id"), 20)
    selected = list(pages.get_page(number))
    if not selected:
        return [], pages.count
    grant = authorize(actor, owner, Purpose.CARE_GOAL, resource=booking_id)
    items = []
    for goal in selected:
        payload = _read(grant, owner, goal)
        review = payload.get("review_on")
        items.append(
            Entry(
                id=goal.pk,
                text=payload["text"],
                state=payload["state"],
                created_at=goal.created_at,
                updated_at=goal.updated_at,
                review_on=date.fromisoformat(review) if review is not None else None,
            )
        )
    return items, pages.count


def for_client(client: Account, number: int) -> tuple[list[Entry], int]:
    require_role(client, Role.CLIENT)
    goals = CareGoal.objects.filter(booking__client=client, booking__client__is_active=True)
    return _page(client, client, goals, number, None)


def review_dates(client: Account, earliest: datetime, start: date, end: date) -> list[date]:
    require_role(client, Role.CLIENT)
    goals = list(
        CareGoal.objects.filter(
            booking__client=client, booking__client__is_active=True, updated_at__gte=earliest
        ).only("id", "payload_ct")
    )
    if not goals:
        return []
    grant = authorize(client, client, Purpose.CARE_GOAL)
    days: set[date] = set()
    for goal in goals:
        payload = _read(grant, client, goal)
        if payload["state"] == State.ACTIVE and (review := payload.get("review_on")):
            day = date.fromisoformat(review)
            if start <= day < end:
                days.add(day)
    return sorted(days)


def for_session(therapist: Account, booking_id: UUID, number: int) -> tuple[list[Entry], int]:
    booking = booked_session(therapist, booking_id)
    goals = CareGoal.objects.filter(
        booking__client=booking.client, booking__slot__therapist=therapist
    )
    return _page(therapist, booking.client, goals, number, booking.pk)


def history(actor: Account, goal_id: UUID, number: int) -> tuple[list[StatusEvent], int]:
    goals = CareGoal.objects.select_related("booking__client").filter(
        pk=goal_id, booking__client__is_active=True
    )
    if actor.role == Role.CLIENT:
        goals = goals.filter(booking__client=actor)
    else:
        require_role(actor, Role.THERAPIST)
        goals = goals.filter(booking__slot__therapist=actor)
    goal = goals.first()
    if goal is None:
        raise NotFoundError
    booking = (
        goal.booking if actor.role == Role.CLIENT else finished_session(actor, goal.booking_id)
    )
    rows = CareGoalStateEvent.objects.filter(goal=goal).order_by("-occurred_at", "-id")
    pages = Paginator(rows, 20)
    selected = list(pages.get_page(number))
    if not selected:
        return [], pages.count
    owner = booking.client
    grant = authorize(actor, owner, Purpose.CARE_GOAL, resource=booking.pk)
    items = []
    for event in selected:
        location = aad("core_caregoalstateevent", "state", event.pk)
        state = State(unseal(grant, owner, location, bytes(event.state_ct)).decode())
        items.append(StatusEvent(state, event.occurred_at))
    return items, pages.count


@transaction.atomic
def change(
    therapist: Account,
    goal_id: UUID,
    state: State,
    review_on: date | None = None,
    *,
    update_review: bool = False,
) -> None:
    require_role(therapist, Role.THERAPIST)
    goal = (
        CareGoal.objects.select_for_update(of=("self",))
        .filter(pk=goal_id, booking__slot__therapist=therapist)
        .first()
    )
    if goal is None:
        raise NotFoundError
    booking = finished_session(therapist, goal.booking_id)
    grant = authorize(therapist, booking.client, Purpose.CARE_GOAL, resource=booking.pk)
    previous = _read(grant, booking.client, goal)
    payload = previous.copy()
    payload["state"] = state
    if update_review:
        chosen = review_on.isoformat() if review_on is not None else None
        if chosen != previous.get("review_on"):
            validate_deadline(review_on)
            if chosen is None:
                payload.pop("review_on", None)
            else:
                payload["review_on"] = chosen
    if previous != payload:
        _write(booking.client, goal, payload)
        goal.save(update_fields=["payload_ct", "updated_at"])
        if state != previous["state"]:
            _record_state(booking.client, goal, state)


def forget(account: Account) -> None:
    CareGoal.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
