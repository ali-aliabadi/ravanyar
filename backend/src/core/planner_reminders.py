"""Private schedule and same-day dismissal for the in-app planner reminder."""

import json
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core import planner
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role
from core.planner_dates import at_tehran_time, tehran_date
from core.verification import require_role


@dataclass(frozen=True)
class Preference:
    at: str | None = None
    dismissed_on: str | None = None
    weekdays: list[int] | None = None


@dataclass(frozen=True)
class Reminder:
    at: str | None
    server_now: datetime
    check_at: datetime | None = None
    due: bool = False
    weekdays: list[int] | None = None


def _location(owner: Account) -> bytes:
    return aad("core_account", "planner_reminder", owner.pk)


def _preference(owner: Account) -> Preference:
    if owner.planner_reminder_ct is None:
        return Preference()
    grant = authorize(owner, owner, Purpose.PLANNER)
    data = unseal(grant, owner, _location(owner), bytes(owner.planner_reminder_ct))
    return Preference(**json.loads(data))


def _save(owner: Account, preference: Preference) -> None:
    data = {field: value for field, value in asdict(preference).items() if value is not None}
    owner.planner_reminder_ct = (
        seal(owner, _location(owner), json.dumps(data).encode())
        if preference.at is not None
        else None
    )
    owner.save(update_fields=["planner_reminder_ct"])


def _lock(owner: Account) -> Account:
    require_role(owner, Role.CLIENT)
    account = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if account is None:
        raise NotFoundError
    return account


@transaction.atomic
def set_schedule(
    owner: Account, at: str | None, weekdays: list[int] | None, *, keep_weekdays: bool
) -> None:
    account = _lock(owner)
    if at is None:
        _save(account, Preference())
        return
    current = _preference(account)
    if keep_weekdays:
        weekdays = current.weekdays
    if weekdays is not None:
        weekdays = sorted(set(weekdays))
        if len(weekdays) == 7:
            weekdays = None
    _save(account, replace(current, at=at, weekdays=weekdays))


@transaction.atomic
def dismiss(owner: Account, day: date) -> None:
    account = _lock(owner)
    if day != tehran_date(timezone.now()):
        return
    current = _preference(account)
    today = day.isoformat()
    if current.at is not None and current.dismissed_on != today:
        _save(account, replace(current, dismissed_on=today))


def _next_check(day: date, when: time, weekdays: list[int] | None) -> datetime:
    if weekdays is None:
        return at_tehran_time(day + timedelta(days=1), when)
    offset = min((weekday - day.weekday()) % 7 or 7 for weekday in weekdays)
    return at_tehran_time(day + timedelta(days=offset), when)


def read(owner: Account, *, include_due: bool) -> Reminder:
    require_role(owner, Role.CLIENT)
    preference = _preference(owner)
    now = timezone.now()
    reminder = Reminder(preference.at, now, weekdays=preference.weekdays)
    if not include_due or preference.at is None:
        return reminder
    day = tehran_date(now)
    when = time.fromisoformat(preference.at)
    ready = at_tehran_time(day, when)
    weekdays = preference.weekdays
    selected = weekdays is None or day.weekday() in weekdays
    if not selected or preference.dismissed_on == day.isoformat():
        return replace(reminder, check_at=_next_check(day, when, weekdays))
    if now < ready:
        return replace(reminder, check_at=ready)
    due = planner.has_tasks_due_on(owner, day, include_exercises=True)
    check_at = (
        at_tehran_time(day + timedelta(days=1), time.min)
        if due
        else _next_check(day, when, weekdays)
    )
    return replace(reminder, check_at=check_at, due=due)
