"""Scheduled educational stages for a workshop's own registrants."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import TypedDict
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core.access import active_workshop_seats
from core.calendar_files import CalendarSlot, private_schedule
from core.crypto import blind_index
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Role, Workshop, WorkshopRegistration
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


def _attendee_seat(client: Account, identity: UUID) -> WorkshopRegistration:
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
    return seat


def attendee(client: Account, identity: UUID) -> list[Scheduled]:
    return _schedule(_attendee_seat(client, identity).workshop)


def calendar(client: Account, identity: UUID, minutes_before: int) -> str:
    seat = _attendee_seat(client, identity)
    now = timezone.now()
    upcoming = [stage for stage in _schedule(seat.workshop) if stage.start_at > now]
    if not upcoming:
        raise WrongStateError
    slots = []
    for stage in upcoming:
        index = blind_index(f"workshop-stage-calendar:{seat.pk}:{stage.minutes_after_start}")
        slots.append(CalendarSlot(f"{index[:32]}@calendar.invalid", stage.start_at))
    return private_schedule(
        product="Workshop Calendar",
        summary="Workshop schedule",
        created=now,
        slots=slots,
        reminder_minutes=minutes_before,
    )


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
