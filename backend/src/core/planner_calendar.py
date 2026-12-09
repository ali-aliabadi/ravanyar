"""Download the outstanding reminders for a private recurring plan."""

from datetime import date, time
from uuid import UUID

from django.utils import timezone

from core import planner
from core.calendar_files import CalendarSlot, private_schedule
from core.errors import WrongStateError
from core.models import Account
from core.planner_dates import at_tehran_time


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
