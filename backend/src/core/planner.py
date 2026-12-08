"""SPEC-0024: encrypted personal tasks and an account-scoped date lookup."""

import json
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import TypedDict
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, QuerySet, When

from core.access import Grant, authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError
from core.models import Account, PersonalTask, Purpose, Role
from core.planner_dates import validate_deadline
from core.verification import require_role


class Priority(StrEnum):
    NORMAL = "normal"
    HIGH = "high"


class Payload(TypedDict):
    title: str
    priority: Priority
    due_on: str | None
    complete: bool


@dataclass(frozen=True)
class Entry:
    id: UUID
    title: str
    priority: Priority
    due_on: str | None
    complete: bool


def _location(task: PersonalTask) -> bytes:
    return aad("core_personaltask", "payload", task.pk)


def _day_index(owner: Account, day: str) -> str:
    return blind_index(f"planner-day:{owner.pk}:{day}")


def _seal(owner: Account, task: PersonalTask, payload: Payload) -> bytes:
    return seal(owner, _location(task), json.dumps(payload, ensure_ascii=False).encode())


def _unseal(grant: Grant, owner: Account, task: PersonalTask) -> Payload:
    payload: Payload = json.loads(unseal(grant, owner, _location(task), bytes(task.payload_ct)))
    return payload


def _owned(owner: Account) -> QuerySet[PersonalTask]:
    require_role(owner, Role.CLIENT)
    return PersonalTask.objects.filter(owner=owner, owner__is_active=True)


def page(owner: Account, number: int, week: date | None) -> tuple[list[Entry], int]:
    tasks = _owned(owner)
    if week is not None:
        start = week.toordinal()
        end = min(start + 6, date.max.toordinal())
        indices = [
            _day_index(owner, date.fromordinal(day).isoformat()) for day in range(start, end + 1)
        ]
        tasks = tasks.filter(day_index__in=indices).order_by(
            Case(*(When(day_index=index, then=offset) for offset, index in enumerate(indices))),
            "-created_at",
            "-id",
        )
    else:
        tasks = tasks.order_by("-created_at", "-id")
    pagination = Paginator(tasks, 20)
    selected = list(pagination.get_page(number))
    if not selected:
        return [], pagination.count
    grant = authorize(owner, owner, Purpose.PLANNER)
    return [Entry(task.pk, **_unseal(grant, owner, task)) for task in selected], pagination.count


def _set_details(
    owner: Account,
    task: PersonalTask,
    title: str,
    priority: Priority,
    due_on: date | None,
    complete: bool,
) -> None:
    day = due_on.isoformat() if due_on is not None else None
    task.day_index = _day_index(owner, day) if day is not None else None
    task.payload_ct = _seal(
        owner,
        task,
        {
            "title": title,
            "priority": priority,
            "due_on": day,
            "complete": complete,
        },
    )


@transaction.atomic
def create(owner: Account, title: str, priority: Priority, due_on: date | None) -> UUID:
    require_role(owner, Role.CLIENT)
    validate_deadline(due_on)
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    task = PersonalTask(owner=client)
    _set_details(client, task, title, priority, due_on, False)
    task.save(force_insert=True)
    return task.pk


def _lock(owner: Account, task_id: UUID) -> tuple[PersonalTask, Payload]:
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
    task, previous = _lock(owner, task_id)
    if due_on is not None and previous["due_on"] != due_on.isoformat():
        validate_deadline(due_on)
    _set_details(task.owner, task, title, priority, due_on, previous["complete"])
    task.save(update_fields=["day_index", "payload_ct"])


@transaction.atomic
def complete(owner: Account, task_id: UUID, done: bool) -> None:
    task, payload = _lock(owner, task_id)
    if payload["complete"] != done:
        payload["complete"] = done
        task.payload_ct = _seal(task.owner, task, payload)
        task.save(update_fields=["payload_ct"])


def delete(owner: Account, task_id: UUID) -> None:
    removed, _ = _owned(owner).filter(pk=task_id).delete()
    if not removed:
        raise NotFoundError


def forget(owner: Account) -> None:
    PersonalTask.objects.filter(owner=owner).delete()
