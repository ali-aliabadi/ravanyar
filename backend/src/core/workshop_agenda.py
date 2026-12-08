"""Scheduled educational stages for a workshop's own registrants."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import TypedDict
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core.access import active_workshop_seats
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Role, Workshop
from core.verification import require_role
from core.workshops import _approved, _one, _own_approved


class Kind(StrEnum):
    WELCOME = "welcome"
    EXAMPLE = "example"
    PRACTICE = "practice"
    DISCUSSION = "discussion"
    WRAP = "wrap"


class Stage(TypedDict):
    kind: Kind
    minutes_after_start: int


@dataclass(frozen=True)
class Scheduled:
    kind: Kind
    minutes_after_start: int
    start_at: datetime


def _schedule(workshop: Workshop) -> list[Scheduled]:
    stages: list[Stage] = workshop.agenda
    return [
        Scheduled(
            stage["kind"],
            stage["minutes_after_start"],
            workshop.start_at + timedelta(minutes=stage["minutes_after_start"]),
        )
        for stage in stages
    ]


def organizer(owner: Account, identity: UUID) -> list[Scheduled]:
    return _schedule(_own_approved(owner, identity))


def attendee(client: Account, identity: UUID) -> list[Scheduled]:
    require_role(client, Role.CLIENT)
    seat = (
        active_workshop_seats(client)
        .filter(workshop_id=identity)
        .select_related("workshop")
        .only("workshop", "workshop__agenda", "workshop__start_at")
        .first()
    )
    if seat is None:
        raise NotFoundError
    return _schedule(seat.workshop)


def week(client: Account, start: datetime, end: datetime) -> tuple[list[datetime], list[Scheduled]]:
    seats = (
        active_workshop_seats(client)
        .filter(workshop__start_at__lt=end, workshop__end_at__gt=start)
        .select_related("workshop")
        .only("workshop", "workshop__start_at", "workshop__agenda")
        .order_by("workshop__start_at", "pk")
    )
    workshops: list[datetime] = []
    stages: list[Scheduled] = []
    for seat in seats:
        if seat.workshop.start_at >= start:
            workshops.append(seat.workshop.start_at)
        stages.extend(stage for stage in _schedule(seat.workshop) if start <= stage.start_at < end)
    return workshops, sorted(stages, key=lambda stage: stage.start_at)


@transaction.atomic
def set_stages(owner: Account, identity: UUID, stages: list[Stage]) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    if workshop.start_at <= timezone.now():
        raise WrongStateError
    ordered = sorted(stages, key=lambda stage: stage["minutes_after_start"])
    starts = {stage["minutes_after_start"] for stage in ordered}
    duration = (workshop.end_at - workshop.start_at).total_seconds()
    if len(starts) != len(ordered) or any(start * 60 >= duration for start in starts):
        raise WrongStateError
    workshop.agenda = ordered
    workshop.save(update_fields=["agenda"])
