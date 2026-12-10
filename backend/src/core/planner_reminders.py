"""Private opt-in time and same-day dismissal for the in-app planner reminder."""

import json
from dataclasses import asdict, dataclass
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


@dataclass(frozen=True)
class Reminder:
    at: str | None
    server_now: datetime
    check_at: datetime | None = None
    due: bool = False


def _location(owner: Account) -> bytes:
    return aad("core_account", "planner_reminder", owner.pk)


def _preference(owner: Account) -> Preference:
    if owner.planner_reminder_ct is None:
        return Preference()
    grant = authorize(owner, owner, Purpose.PLANNER)
    data = unseal(grant, owner, _location(owner), bytes(owner.planner_reminder_ct))
    return Preference(**json.loads(data))


def _save(owner: Account, preference: Preference) -> None:
    owner.planner_reminder_ct = (
        seal(owner, _location(owner), json.dumps(asdict(preference)).encode())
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
def set_time(owner: Account, at: str | None) -> None:
    account = _lock(owner)
    if at is None:
        _save(account, Preference())
        return
    _save(account, Preference(at, _preference(account).dismissed_on))


@transaction.atomic
def dismiss(owner: Account, day: date) -> None:
    account = _lock(owner)
    if day != tehran_date(timezone.now()):
        return
    current = _preference(account)
    today = day.isoformat()
    if current.at is not None and current.dismissed_on != today:
        _save(account, Preference(current.at, today))


def read(owner: Account, *, include_due: bool) -> Reminder:
    require_role(owner, Role.CLIENT)
    preference = _preference(owner)
    now = timezone.now()
    if not include_due or preference.at is None:
        return Reminder(preference.at, now)
    day = tehran_date(now)
    when = time.fromisoformat(preference.at)
    ready = at_tehran_time(day, when)
    if preference.dismissed_on == day.isoformat():
        return Reminder(preference.at, now, at_tehran_time(day + timedelta(days=1), when))
    if now < ready:
        return Reminder(preference.at, now, ready)
    due = planner.has_tasks_due_on(owner, day, include_exercises=True)
    check_at = at_tehran_time(day + timedelta(days=1), time.min if due else when)
    return Reminder(preference.at, now, check_at, due)
