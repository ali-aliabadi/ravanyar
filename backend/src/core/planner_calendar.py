"""Download the outstanding reminders for a private recurring plan."""

from datetime import UTC, date, time
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core import planner, workshop_agenda
from core.calendar_files import CalendarSlot, private_event, private_schedule
from core.crypto import blind_index
from core.errors import WrongStateError
from core.models import Account, Role
from core.planner_dates import agenda_bounds, at_tehran_time
from core.verification import require_role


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


def learning_week(owner: Account, week: date, minutes_before: int) -> str:
    require_role(owner, Role.CLIENT)
    _, start, end = agenda_bounds(week)
    now = timezone.now()
    workshops, stages = workshop_agenda.week(owner, start, end)
    starts = set(workshops + planner.academic_starts(owner, start, end))
    starts.update(stage.start_at for stage in stages)
    reminders = []
    for instant in sorted(starts):
        if instant > now:
            stamp = instant.astimezone(UTC).isoformat()
            alias = blind_index(f"learning-calendar:{owner.pk}:{stamp}")[:32]
            reminders.append(CalendarSlot(f"{alias}@learning.invalid", instant))
    if not reminders:
        raise WrongStateError
    return private_schedule(
        product="Learning Calendar",
        summary="Learning reminder",
        created=now,
        slots=reminders,
        reminder_minutes=minutes_before,
    )
