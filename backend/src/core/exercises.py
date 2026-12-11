"""SPEC-0012: exercises between a client and the therapist on a finished appointment."""

import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from itertools import chain
from typing import NotRequired, TypedDict
from uuid import UUID, uuid4

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from core.access import Grant, authorize, seal, unseal
from core.booking import SESSION
from core.calendar_files import private_event
from core.crypto import aad, blind_index
from core.editorial_resources import catalog, require_published
from core.errors import BadDeadlineError, NotFoundError, WrongStateError
from core.models import Account, Booking, BookingStatus, Exercise, Purpose, Review, Role
from core.planner_dates import at_tehran_time, tehran_today, validate_deadline
from core.resources import Resource, ResourceId
from core.verification import require_role

MAX_REPEAT_DAYS = 61
MAX_REPEAT_WEEKS = 1 + (MAX_REPEAT_DAYS - 1) // 7


class Payload(TypedDict):
    text: str
    complete: bool
    resource_id: NotRequired[str]
    due_on: NotRequired[str]
    series_id: NotRequired[str]


@dataclass(frozen=True)
class Entry:
    id: UUID
    session_at: datetime
    text: str
    complete: bool
    resource: Resource | None
    due_on: date | None
    overdue: bool
    series_id: UUID | None = None


@dataclass(frozen=True)
class Deadline:
    id: UUID
    due_on: date
    complete: bool
    label: str


@dataclass(frozen=True)
class Progress:
    assigned: int
    completed: int


@dataclass(frozen=True)
class AssignedResource:
    id: UUID
    resource: Resource
    complete: bool


PAGE_SIZE = 20


def _location(entry: Exercise) -> bytes:
    return aad("core_exercise", "payload", entry.pk)


def _series_index(booking_id: UUID, series_id: UUID) -> str:
    return blind_index(f"exercise-series:{booking_id}:{series_id}")


def _payload(grant: Grant, owner: Account, entry: Exercise) -> Payload:
    payload: Payload = json.loads(unseal(grant, owner, _location(entry), bytes(entry.payload_ct)))
    return payload


def _sealed(owner: Account, entry: Exercise, payload: Payload) -> bytes:
    return seal(owner, _location(entry), json.dumps(payload, ensure_ascii=False).encode())


def _sessions(therapist: Account) -> QuerySet[Booking]:
    require_role(therapist, Role.THERAPIST)
    return Booking.objects.filter(
        slot__therapist=therapist,
        slot__therapist__is_active=True,
        slot__therapist__therapist_profile__status=Review.APPROVED,
        client__is_active=True,
    )


def recent_sessions(therapist: Account) -> QuerySet[Booking]:
    return (
        _sessions(therapist)
        .filter(status=BookingStatus.BOOKED, slot__start_at__lte=timezone.now() - SESSION)
        .select_related("slot")
        .order_by("-slot__start_at", "-id")[:30]
    )


def booked_session(therapist: Account, booking_id: UUID) -> Booking:
    booking = _sessions(therapist).select_related("slot", "client").filter(pk=booking_id).first()
    if booking is None:
        raise NotFoundError
    if booking.status != BookingStatus.BOOKED:
        raise WrongStateError
    return booking


def finished_session(therapist: Account, booking_id: UUID) -> Booking:
    booking = booked_session(therapist, booking_id)
    if booking.slot.start_at > timezone.now() - SESSION:
        raise WrongStateError
    return booking


@transaction.atomic
def assign(
    therapist: Account,
    booking_id: UUID,
    text: str,
    resource_id: ResourceId | None = None,
    due_on: date | None = None,
    *,
    repeat_days: int = 1,
    repeat_weeks: int = 1,
) -> UUID:
    booking = finished_session(therapist, booking_id)
    validate_deadline(due_on)
    if (
        not 1 <= repeat_days <= MAX_REPEAT_DAYS
        or not 1 <= repeat_weeks <= MAX_REPEAT_WEEKS
        or (repeat_days > 1 and repeat_weeks > 1)
    ):
        raise BadDeadlineError
    occurrences = max(repeat_days, repeat_weeks)
    interval = 7 if repeat_weeks > 1 else 1
    if occurrences > 1 and due_on is None:
        raise BadDeadlineError
    if due_on is not None:
        validate_deadline(due_on + timedelta(days=(occurrences - 1) * interval))
    # Account deletion locks its account row before removing exercises.
    accounts = {
        account.pk: account
        for account in Account.objects.select_for_update()
        .filter(pk__in=[therapist.pk, booking.client_id])
        .order_by("pk")
    }
    owner = accounts[booking.client_id]
    if not owner.is_active or not accounts[therapist.pk].is_active:
        raise NotFoundError
    payload: Payload = {"text": text, "complete": False}
    index = ""
    if occurrences > 1:
        series = uuid4()
        payload["series_id"] = str(series)
        index = _series_index(booking.pk, series)
    if resource_id is not None:
        require_published(resource_id)
        payload["resource_id"] = resource_id
    entries = []
    for offset in range(occurrences):
        entry = Exercise(booking=booking, series_index=index)
        if due_on is not None:
            payload["due_on"] = (due_on + timedelta(days=offset * interval)).isoformat()
        entry.payload_ct = _sealed(owner, entry, payload)
        entries.append(entry)
    Exercise.objects.bulk_create(entries)
    return entries[0].pk


def _page(
    actor: Account, owner: Account, entries: QuerySet[Exercise], number: int
) -> tuple[list[Entry], int]:
    page = Paginator(
        entries.select_related("booking__slot").order_by("-created_at", "-id"), PAGE_SIZE
    )
    selected = list(page.get_page(number))
    if not selected:
        return [], page.count
    grant = authorize(actor, owner, Purpose.EXERCISE)
    today = tehran_today()
    published: dict[str, Resource] = {resource.id: resource for resource in catalog()}
    items = []
    for entry in selected:
        payload = _payload(grant, owner, entry)
        resource_id = payload.get("resource_id")
        resource = published.get(resource_id) if resource_id else None
        due_field = payload.get("due_on")
        due_on = date.fromisoformat(due_field) if due_field else None
        series = payload.get("series_id")
        items.append(
            Entry(
                entry.pk,
                entry.booking.slot.start_at,
                payload["text"],
                payload["complete"],
                resource,
                due_on,
                due_on is not None and due_on < today and not payload["complete"],
                UUID(series) if series else None,
            )
        )
    return items, page.count


def client_page(client: Account, number: int) -> tuple[list[Entry], int]:
    require_role(client, Role.CLIENT)
    return _page(client, client, Exercise.objects.filter(booking__client=client), number)


def client_entry(client: Account, entry_id: UUID) -> Entry:
    require_role(client, Role.CLIENT)
    entries = Exercise.objects.filter(
        pk=entry_id, booking__client=client, booking__client__is_active=True
    )
    items, _ = _page(client, client, entries, 1)
    if not items:
        raise NotFoundError
    return items[0]


def client_resources(client: Account, number: int) -> tuple[list[AssignedResource], int]:
    require_role(client, Role.CLIENT)
    rows = (
        Exercise.objects.filter(booking__client=client, booking__client__is_active=True)
        .only("id", "payload_ct")
        .order_by("-created_at", "-id")
        .iterator(chunk_size=100)
    )
    first = next(rows, None)
    if first is None:
        return [], 0
    grant = authorize(client, client, Purpose.EXERCISE)
    published: dict[str, Resource] = {resource.id: resource for resource in catalog()}
    offset = (number - 1) * PAGE_SIZE
    items: list[AssignedResource] = []
    count = 0
    for row in chain((first,), rows):
        payload = _payload(grant, client, row)
        resource = published.get(payload.get("resource_id", ""))
        if resource is None:
            continue
        if offset <= count < offset + PAGE_SIZE:
            items.append(AssignedResource(row.pk, resource, payload["complete"]))
        count += 1
    return items, count


def _recent_assignments(
    client: Account, earliest_assignment: datetime, end: datetime
) -> QuerySet[Exercise]:
    require_role(client, Role.CLIENT)
    return Exercise.objects.filter(
        booking__client=client,
        created_at__gte=earliest_assignment,
        created_at__lt=end,
    ).only("id", "payload_ct")


def has_due(client: Account, earliest_assignment: datetime, start: datetime, end: datetime) -> bool:
    assignments = _recent_assignments(client, earliest_assignment, end)
    grant = authorize(client, client, Purpose.EXERCISE)
    day = start.date().isoformat()
    for entry in assignments.iterator():
        payload = _payload(grant, client, entry)
        if not payload["complete"] and payload.get("due_on") == day:
            return True
    return False


def deadlines(
    client: Account, earliest_assignment: datetime, start: datetime, end: datetime
) -> list[Deadline]:
    exercises = list(
        _recent_assignments(client, earliest_assignment, end).order_by("created_at", "id")
    )
    if not exercises:
        return []
    grant = authorize(client, client, Purpose.EXERCISE)
    published: dict[str, Resource] = {resource.id: resource for resource in catalog()}
    items = []
    for entry in exercises:
        payload = _payload(grant, client, entry)
        if value := payload.get("due_on"):
            due = date.fromisoformat(value)
            if start.date() <= due < end.date():
                resource = published.get(payload.get("resource_id", ""))
                label = resource.title if resource else payload["text"][:120] or "تمرین"
                items.append(Deadline(entry.pk, due, payload["complete"], label))
    return sorted(items, key=lambda item: item.due_on)


def therapist_page(therapist: Account, booking_id: UUID, number: int) -> tuple[list[Entry], int]:
    booking = finished_session(therapist, booking_id)
    return _page(therapist, booking.client, Exercise.objects.filter(booking=booking), number)


@transaction.atomic
def withdraw(therapist: Account, booking_id: UUID, entry_id: UUID) -> None:
    booking = finished_session(therapist, booking_id)
    entry = Exercise.objects.select_for_update().filter(booking=booking, pk=entry_id).first()
    if entry is None:
        raise NotFoundError
    grant = authorize(therapist, booking.client, Purpose.EXERCISE)
    if _payload(grant, booking.client, entry)["complete"]:
        raise WrongStateError
    entry.delete()


@transaction.atomic
def stop_series(therapist: Account, booking_id: UUID, series_id: UUID) -> None:
    booking = finished_session(therapist, booking_id)
    entries = list(
        Exercise.objects.select_for_update()
        .filter(booking=booking, series_index=_series_index(booking_id, series_id))
        .order_by("pk")
    )
    if not entries:
        raise NotFoundError
    grant = authorize(therapist, booking.client, Purpose.EXERCISE)
    today = tehran_today()
    pending = []
    for entry in entries:
        payload = _payload(grant, booking.client, entry)
        due_on = payload.get("due_on")
        if due_on and date.fromisoformat(due_on) >= today and not payload["complete"]:
            pending.append(entry.pk)
    Exercise.objects.filter(pk__in=pending).delete()


def progress(therapist: Account, booking_id: UUID) -> Progress | None:
    booking = finished_session(therapist, booking_id)
    entries = (
        Exercise.objects.filter(booking=booking).only("id", "payload_ct").iterator(chunk_size=100)
    )
    first = next(entries, None)
    if first is None:
        return None
    grant = authorize(therapist, booking.client, Purpose.EXERCISE, resource=booking.pk)
    assigned = 1
    completed = int(_payload(grant, booking.client, first)["complete"])
    for entry in entries:
        assigned += 1
        completed += int(_payload(grant, booking.client, entry)["complete"])
    return Progress(assigned, completed)


def _lock_owned_entry(client: Account, entry_id: UUID) -> Exercise:
    require_role(client, Role.CLIENT)
    entry = (
        Exercise.objects.select_for_update(of=("self",))
        .select_related("booking__client")
        .filter(pk=entry_id, booking__client=client, booking__client__is_active=True)
        .first()
    )
    if entry is None:
        raise NotFoundError
    return entry


@transaction.atomic
def reminder(client: Account, entry_id: UUID, at: time, minutes_before: int) -> str:
    entry = _lock_owned_entry(client, entry_id)
    owner = entry.booking.client
    grant = authorize(client, owner, Purpose.EXERCISE)
    payload = _payload(grant, owner, entry)
    due_on = payload.get("due_on")
    if not due_on or payload["complete"]:
        raise WrongStateError
    start = at_tehran_time(date.fromisoformat(due_on), at)
    now = timezone.now()
    if start <= now:
        raise WrongStateError
    alias = blind_index(f"exercise-calendar:{client.pk}:{entry_id}")[:32]
    return private_event(
        uid=f"{alias}@planner.invalid",
        summary="Exercise reminder",
        product="Exercise Calendar",
        created=now,
        start=start,
        reminder_minutes=minutes_before,
    )


@transaction.atomic
def set_completion(client: Account, entry_id: UUID, complete: bool) -> None:
    entry = _lock_owned_entry(client, entry_id)
    owner = entry.booking.client
    grant = authorize(client, owner, Purpose.EXERCISE)
    payload = _payload(grant, owner, entry)
    if payload["complete"] != complete:
        payload["complete"] = complete
        entry.payload_ct = _sealed(owner, entry, payload)
        entry.save(update_fields=["payload_ct"])


def forget(account: Account) -> None:
    mine = Q(booking__client=account) | Q(booking__slot__therapist=account)
    Exercise.objects.filter(mine).delete()
