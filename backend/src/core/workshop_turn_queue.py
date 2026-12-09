"""A short-lived, opt-in FIFO for in-person academic workshops."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from core import workshops
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Role, Workshop, WorkshopRegistration
from core.models.workshop import Delivery, WorkshopTurn
from core.verification import require_role

VERSION = "workshop-turn-draft-1"


class TurnState(StrEnum):
    NONE = "none"
    WAITING = "waiting"
    CALLED = "called"


@dataclass(frozen=True)
class Queue:
    waiting: UUID | None
    called: UUID | None


def _running(identity: UUID, *, organizer: Account | None = None, lock: bool = False) -> Workshop:
    if organizer is not None:
        require_role(organizer, Role.THERAPIST)
    now = timezone.now()
    rows = (
        workshops.published()
        .filter(pk=identity, start_at__lte=now, end_at__gt=now, delivery=Delivery.IN_PERSON)
        .exclude(study_case="", research_reading="")
    )
    if organizer is not None:
        rows = rows.filter(organizer=organizer)
    if lock:
        rows = rows.select_for_update(of=("self",))
    workshop = rows.first()
    if workshop is None or workshop.end_at <= timezone.now():
        raise NotFoundError
    return workshop


def _seat(client: Account, identity: UUID) -> WorkshopRegistration:
    require_role(client, Role.CLIENT)
    seat = WorkshopRegistration.objects.filter(
        client=client, client__is_active=True, workshop_id=identity, cancelled_at=None
    ).first()
    if seat is None:
        raise NotFoundError
    return seat


def status(client: Account, identity: UUID) -> TurnState:
    _running(identity)
    seat = _seat(client, identity)
    ticket = WorkshopTurn.objects.filter(registration=seat, version=VERSION).first()
    if ticket is None:
        return TurnState.NONE
    return TurnState.CALLED if ticket.called_at is not None else TurnState.WAITING


@transaction.atomic
def request_turn(client: Account, identity: UUID, version: str) -> None:
    _running(identity, lock=True)
    seat = _seat(client, identity)
    if version != VERSION:
        raise OutdatedVersionError
    WorkshopTurn.objects.filter(registration=seat).exclude(version=version).delete()
    WorkshopTurn.objects.get_or_create(registration=seat, defaults={"version": version})


@transaction.atomic
def withdraw_turn(client: Account, identity: UUID) -> None:
    _running(identity, lock=True)
    WorkshopTurn.objects.filter(registration=_seat(client, identity)).delete()


def _queue(workshop: Workshop) -> QuerySet[WorkshopTurn]:
    return WorkshopTurn.objects.filter(
        registration__workshop=workshop,
        registration__cancelled_at=None,
        registration__client__is_active=True,
        registration__client__role=Role.CLIENT,
        version=VERSION,
    ).order_by("requested_at", "id")


def _queue_state(rows: QuerySet[WorkshopTurn]) -> Queue:
    waiting = rows.filter(called_at__isnull=True).values_list("pk", flat=True).first()
    called = rows.filter(called_at__isnull=False).values_list("pk", flat=True).first()
    return Queue(waiting, called)


def view(organizer: Account, identity: UUID) -> Queue:
    return _queue_state(_queue(_running(identity, organizer=organizer)))


@transaction.atomic
def call(organizer: Account, identity: UUID, ticket: UUID) -> None:
    rows = _queue(_running(identity, organizer=organizer, lock=True))
    state = _queue_state(rows)
    if state.called is not None or state.waiting != ticket:
        raise WrongStateError
    rows.filter(pk=ticket).update(called_at=timezone.now())


@transaction.atomic
def complete(organizer: Account, identity: UUID, ticket: UUID) -> None:
    rows = _queue(_running(identity, organizer=organizer, lock=True))
    if not rows.filter(pk=ticket, called_at__isnull=False).delete()[0]:
        raise WrongStateError


def expire() -> int:
    return WorkshopTurn.objects.filter(
        Q(registration__workshop__end_at__lte=timezone.now())
        | Q(registration__workshop__published_at__isnull=True)
        | Q(registration__client__is_active=False)
    ).delete()[0]
