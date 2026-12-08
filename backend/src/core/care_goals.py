"""SPEC-0037: therapist-authored goals in the client's clinical record."""

import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import TypedDict
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, QuerySet

from core.access import Grant, authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.exercises import booked_session, finished_session
from core.models import Account, CareGoal, Purpose, Role
from core.verification import require_role


class State(StrEnum):
    ACTIVE = "active"
    REACHED = "reached"
    CLOSED = "closed"


class Payload(TypedDict):
    text: str
    state: State


@dataclass(frozen=True)
class Entry:
    id: UUID
    text: str
    state: State
    created_at: datetime
    updated_at: datetime


def _location(goal: CareGoal) -> bytes:
    return aad("core_caregoal", "payload", goal.pk)


def _read(grant: Grant, owner: Account, goal: CareGoal) -> Payload:
    payload: Payload = json.loads(unseal(grant, owner, _location(goal), bytes(goal.payload_ct)))
    return payload


def _write(owner: Account, goal: CareGoal, payload: Payload) -> None:
    goal.payload_ct = seal(owner, _location(goal), json.dumps(payload, ensure_ascii=False).encode())


@transaction.atomic
def create(therapist: Account, booking_id: UUID, text: str) -> UUID:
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
    goal = CareGoal(booking=booking)
    _write(booking.client, goal, {"text": text, "state": State.ACTIVE})
    goal.save(force_insert=True)
    return goal.pk


def _page(
    actor: Account, owner: Account, goals: QuerySet[CareGoal], number: int, booking_id: UUID | None
) -> tuple[list[Entry], int]:
    pages = Paginator(goals.order_by("-created_at", "-id"), 20)
    selected = list(pages.get_page(number))
    if not selected:
        return [], pages.count
    grant = authorize(actor, owner, Purpose.CARE_GOAL, resource=booking_id)
    return [
        Entry(
            goal.pk,
            created_at=goal.created_at,
            updated_at=goal.updated_at,
            **_read(grant, owner, goal),
        )
        for goal in selected
    ], pages.count


def for_client(client: Account, number: int) -> tuple[list[Entry], int]:
    require_role(client, Role.CLIENT)
    goals = CareGoal.objects.filter(booking__client=client, booking__client__is_active=True)
    return _page(client, client, goals, number, None)


def for_session(therapist: Account, booking_id: UUID, number: int) -> tuple[list[Entry], int]:
    booking = booked_session(therapist, booking_id)
    goals = CareGoal.objects.filter(
        booking__client=booking.client, booking__slot__therapist=therapist
    )
    return _page(therapist, booking.client, goals, number, booking.pk)


@transaction.atomic
def change(therapist: Account, goal_id: UUID, state: State) -> None:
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
    payload = _read(grant, booking.client, goal)
    if state != payload["state"]:
        payload["state"] = state
        _write(booking.client, goal, payload)
        goal.save(update_fields=["payload_ct", "updated_at"])


def forget(account: Account) -> None:
    CareGoal.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
