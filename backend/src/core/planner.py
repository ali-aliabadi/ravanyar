"""SPEC-0024: encrypted personal tasks and an account-scoped date lookup."""

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import NotRequired, TypedDict
from uuid import UUID, uuid4

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, QuerySet, When

from core import care_goals, exercises, mentoring_requests, workshop_agenda
from core.access import Grant, authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import BadDeadlineError, IncompleteError, NotFoundError, WrongStateError
from core.models import (
    Account,
    Booking,
    BookingStatus,
    PersonalTask,
    PlannerSubscription,
    Purpose,
    Role,
)
from core.planner_dates import agenda_bounds, tehran_today, validate_deadline
from core.verification import require_role

_OVERDUE_DAYS = timedelta(days=7)


class Priority(StrEnum):
    NORMAL = "normal"
    HIGH = "high"


class Cadence(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"


class Payload(TypedDict):
    title: str
    priority: Priority
    due_on: str | None
    complete: bool
    cadence: NotRequired[Cadence]


@dataclass(frozen=True)
class Entry:
    id: UUID
    title: str
    priority: Priority
    due_on: str | None
    complete: bool
    series_id: UUID | None
    cadence: Cadence | None = None


@dataclass(frozen=True)
class Appointment:
    start_at: datetime


@dataclass(frozen=True)
class Agenda:
    appointments: list[Appointment]
    exercises: list[exercises.Deadline]
    academic_sessions: list[Appointment]
    workshops: list[Appointment]
    goal_reviews: list[date]
    workshop_stages: list[workshop_agenda.Scheduled]


def academic_starts(owner: Account, start: datetime, end: datetime) -> list[datetime]:
    times = (
        mentoring_requests.sent(owner)
        .filter(
            mentor__is_active=True,
            confirmed_at__isnull=False,
            proposed_start__gte=start,
            proposed_start__lt=end,
        )
        .order_by("proposed_start", "id")
        .values_list("proposed_start", flat=True)
    )
    return [instant for instant in times if instant is not None]


def agenda(owner: Account, week: date) -> Agenda:
    require_role(owner, Role.CLIENT)
    earliest, start, end = agenda_bounds(week)
    bookings = (
        Booking.objects.filter(
            client=owner,
            status=BookingStatus.BOOKED,
            slot__start_at__gte=start,
            slot__start_at__lt=end,
        )
        .order_by("slot__start_at", "id")
        .values_list("slot__start_at", flat=True)
    )
    appointments = [Appointment(time) for time in bookings]
    academic = [Appointment(instant) for instant in academic_starts(owner, start, end)]
    workshop_times, stages = workshop_agenda.week(owner, start, end)
    return Agenda(
        appointments,
        exercises.deadlines(owner, earliest, start, end),
        academic,
        [Appointment(instant) for instant in workshop_times],
        care_goals.review_dates(owner, earliest, start.date(), end.date()),
        stages,
    )


def _location(task: PersonalTask) -> bytes:
    return aad("core_personaltask", "payload", task.pk)


def _day_index(owner: Account, day: str) -> str:
    return blind_index(f"planner-day:{owner.pk}:{day}")


def _seal(owner: Account, task: PersonalTask, payload: Payload) -> bytes:
    return seal(owner, _location(task), json.dumps(payload, ensure_ascii=False).encode())


def _unseal(grant: Grant, owner: Account, task: PersonalTask) -> Payload:
    payload: Payload = json.loads(unseal(grant, owner, _location(task), bytes(task.payload_ct)))
    if task.series_id is not None:
        payload.setdefault("cadence", Cadence.WEEKLY)
    return payload


def _owned(owner: Account) -> QuerySet[PersonalTask]:
    require_role(owner, Role.CLIENT)
    return PersonalTask.objects.filter(owner=owner, owner__is_active=True)


def has_tasks_due_today(owner: Account, *, include_exercises: bool = False) -> bool:
    today = tehran_today()
    tasks = _owned(owner).filter(day_index=_day_index(owner, today.isoformat()))
    grant = authorize(owner, owner, Purpose.PLANNER)
    if any(not _unseal(grant, owner, task)["complete"] for task in tasks.iterator()):
        return True
    return include_exercises and exercises.has_due(owner, *agenda_bounds(today, days=1))


def pending_dates(owner: Account, start: date, end: date) -> set[date]:
    days = {
        _day_index(owner, day.isoformat()): day
        for day in (start + timedelta(days=offset) for offset in range((end - start).days))
    }
    tasks = _owned(owner).filter(day_index__in=days).order_by()
    grant = authorize(owner, owner, Purpose.PLANNER)
    return {
        days[task.day_index]
        for task in tasks.iterator()
        if task.day_index is not None and not _unseal(grant, owner, task)["complete"]
    }


def _dated_tasks(
    owner: Account, tasks: QuerySet[PersonalTask], week: date
) -> QuerySet[PersonalTask]:
    start = week.toordinal()
    end = min(start + 6, date.max.toordinal())
    indices = [
        _day_index(owner, date.fromordinal(day).isoformat()) for day in range(start, end + 1)
    ]
    return tasks.filter(day_index__in=indices).order_by(
        Case(*(When(day_index=index, then=offset) for offset, index in enumerate(indices))),
        "-created_at",
        "-id",
    )


def page(
    owner: Account, number: int, week: date | None, *, day: date | None = None
) -> tuple[list[Entry], int]:
    tasks = _owned(owner)
    if day is not None:
        if week is not None:
            raise BadDeadlineError
        tasks = tasks.filter(day_index=_day_index(owner, day.isoformat()))
    if week is not None:
        tasks = _dated_tasks(owner, tasks, week)
    else:
        tasks = tasks.order_by("-created_at", "-id")
    pagination = Paginator(tasks, 20)
    selected = list(pagination.get_page(number))
    if not selected:
        return [], pagination.count
    grant = authorize(owner, owner, Purpose.PLANNER)
    return [
        Entry(task.pk, series_id=task.series_id, **_unseal(grant, owner, task)) for task in selected
    ], pagination.count


def overdue_page(owner: Account, number: int) -> tuple[list[Entry], int]:
    tasks = _dated_tasks(owner, _owned(owner), tehran_today() - _OVERDUE_DAYS)
    grant = authorize(owner, owner, Purpose.PLANNER)
    unfinished = []
    for task in tasks.iterator():
        payload = _unseal(grant, owner, task)
        if not payload["complete"]:
            unfinished.append(Entry(task.pk, series_id=task.series_id, **payload))
    pagination = Paginator(unfinished, 20)
    return list(pagination.get_page(number)), pagination.count


def overdue_exercises(owner: Account) -> list[exercises.Deadline]:
    earliest, start, end = agenda_bounds(tehran_today() - _OVERDUE_DAYS)
    return [item for item in exercises.deadlines(owner, earliest, start, end) if not item.complete]


def today_exercises(owner: Account) -> list[exercises.Deadline]:
    return exercises.deadlines(owner, *agenda_bounds(tehran_today(), days=1))


def _set_details(
    owner: Account,
    task: PersonalTask,
    title: str,
    priority: Priority,
    due_on: date | None,
    complete: bool,
    cadence: Cadence | None,
) -> None:
    day = due_on.isoformat() if due_on is not None else None
    task.day_index = _day_index(owner, day) if day is not None else None
    payload: Payload = {"title": title, "priority": priority, "due_on": day, "complete": complete}
    if cadence is not None:
        payload["cadence"] = cadence
    task.payload_ct = _seal(owner, task, payload)


@transaction.atomic
def create(
    owner: Account,
    title: str,
    priority: Priority,
    due_on: date | None,
    weeks: int = 1,
    days: int = 1,
) -> UUID:
    require_role(owner, Role.CLIENT)
    validate_deadline(due_on)
    dates: list[date | None] = [due_on]
    series_id = None
    cadence = None
    count = max(weeks, days)
    if count > 1:
        if due_on is None:
            raise IncompleteError
        cadence = Cadence.DAILY if days > 1 else Cadence.WEEKLY
        interval = timedelta(days=1 if cadence == Cadence.DAILY else 7)
        validate_deadline(due_on + interval * (count - 1))
        dates = [due_on + interval * offset for offset in range(count)]
        series_id = uuid4()
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    tasks = []
    for day in dates:
        task = PersonalTask(owner=client, series_id=series_id)
        _set_details(client, task, title, priority, day, False, cadence)
        tasks.append(task)
    PersonalTask.objects.bulk_create(tasks)
    return tasks[0].pk


def lock_task(owner: Account, task_id: UUID) -> tuple[PersonalTask, Payload]:
    task = (
        _owned(owner)
        .select_for_update(of=("self",))
        .select_related("owner")
        .filter(pk=task_id)
        .first()
    )
    if task is None:
        raise NotFoundError
    grant = authorize(owner, task.owner, Purpose.PLANNER)
    return task, _unseal(grant, task.owner, task)


@transaction.atomic
def edit(
    owner: Account, task_id: UUID, title: str, priority: Priority, due_on: date | None
) -> None:
    task, previous = lock_task(owner, task_id)
    if due_on is not None and previous["due_on"] != due_on.isoformat():
        validate_deadline(due_on)
    _set_details(
        task.owner, task, title, priority, due_on, previous["complete"], previous.get("cadence")
    )
    task.save(update_fields=["day_index", "payload_ct"])


@transaction.atomic
def complete(owner: Account, task_id: UUID, done: bool) -> None:
    task, payload = lock_task(owner, task_id)
    if payload["complete"] != done:
        payload["complete"] = done
        task.payload_ct = _seal(task.owner, task, payload)
        task.save(update_fields=["payload_ct"])


def delete(owner: Account, task_id: UUID) -> None:
    removed, _ = _owned(owner).filter(pk=task_id).delete()
    if not removed:
        raise NotFoundError


def series_entries(owner: Account, series_id: UUID) -> list[Entry]:
    rows = list(_owned(owner).filter(series_id=series_id).only("id", "payload_ct", "series_id"))
    if not rows:
        raise NotFoundError
    grant = authorize(owner, owner, Purpose.PLANNER)
    return [Entry(row.pk, series_id=series_id, **_unseal(grant, owner, row)) for row in rows]


def series_progress(owner: Account, series_id: UUID) -> tuple[int, int]:
    entries = series_entries(owner, series_id)
    return sum(entry.complete for entry in entries), len(entries)


def _upcoming_series(owner: Account, series_id: UUID) -> list[tuple[PersonalTask, Payload]]:
    rows = _owned(owner).filter(series_id=series_id)
    ordered = list(rows.select_for_update(of=("self",)).order_by("id"))
    if not ordered:
        raise NotFoundError
    grant = authorize(owner, owner, Purpose.PLANNER)
    today = tehran_today().isoformat()
    upcoming = []
    for task in ordered:
        payload = _unseal(grant, owner, task)
        if payload["due_on"] is not None and payload["due_on"] >= today and not payload["complete"]:
            upcoming.append((task, payload))
    return upcoming


@transaction.atomic
def stop_series(owner: Account, series_id: UUID) -> None:
    tasks = _upcoming_series(owner, series_id)
    _owned(owner).filter(pk__in=[task.pk for task, _ in tasks]).delete()


@transaction.atomic
def edit_series(owner: Account, series_id: UUID, title: str, priority: Priority) -> None:
    tasks = _upcoming_series(owner, series_id)
    if not tasks:
        raise WrongStateError
    changed = []
    for task, payload in tasks:
        if payload["title"] != title or payload["priority"] != priority:
            payload["title"] = title
            payload["priority"] = priority
            task.payload_ct = _seal(owner, task, payload)
            changed.append(task)
    PersonalTask.objects.bulk_update(changed, ["payload_ct"])


def forget_subscription(owner: Account) -> None:
    PlannerSubscription.objects.filter(owner=owner).delete()


def forget(owner: Account) -> None:
    forget_subscription(owner)
    PersonalTask.objects.filter(owner=owner).delete()
