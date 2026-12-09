"""Download the outstanding reminders for a private recurring plan."""

from datetime import date, time
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core import planner
from core.calendar_files import CalendarSlot, private_event, private_schedule
from core.errors import WrongStateError
from core.models import Account
from core.planner_dates import at_tehran_time


@transaction.atomic
def task_calendar(owner: Account, task_id: UUID, at: time, minutes_before: int) -> str:
    task, payload = planner.lock_task(owner, task_id)
    if payload["due_on"] is None or payload["complete"]:
        raise WrongStateError
    start = at_tehran_time(date.fromisoformat(payload["due_on"]), at)
    now = timezone.now()
    if start <= now:
        raise WrongStateError
    return private_event(
        uid=f"{task.pk}@planner.invalid",
        summary="Planner reminder",
        product="Planner Calendar",
        created=now,
        start=start,
        reminder_minutes=minutes_before,
    )


def series_calendar(owner: Account, series_id: UUID, at: time, minutes_before: int) -> str:
    now = timezone.now()
    reminders = []
    for entry in planner.series_entries(owner, series_id):
        if entry.complete or entry.due_on is None:
            continue
        start = at_tehran_time(date.fromisoformat(entry.due_on), at)
        if start > now:
            reminders.append(CalendarSlot(f"{entry.id}@planner.invalid", start))
    if not reminders:
        raise WrongStateError
    return private_schedule(
        product="Planner Calendar",
        summary="Planner reminder",
        created=now,
        slots=sorted(reminders, key=lambda slot: (slot.start, slot.uid)),
        reminder_minutes=minutes_before,
    )
