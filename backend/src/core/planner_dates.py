from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from core.errors import BadDeadlineError

_TEHRAN = ZoneInfo("Asia/Tehran")
_HORIZON = timedelta(days=60)


def at_tehran_time(day: date, local_time: time) -> datetime:
    return datetime.combine(day, local_time, tzinfo=_TEHRAN)


def agenda_bounds(start: date, *, days: int = 7) -> tuple[datetime, datetime, datetime]:
    if not 2 <= start.year <= 9998:
        raise BadDeadlineError
    end = start + timedelta(days=days)
    return (
        at_tehran_time(start - _HORIZON, time.min),
        at_tehran_time(start, time.min),
        at_tehran_time(end, time.min),
    )


def tehran_today() -> date:
    return timezone.localdate(timezone=_TEHRAN)


def tehran_date(instant: datetime) -> date:
    return timezone.localdate(instant, _TEHRAN)


def history_bounds(days: int) -> tuple[datetime, datetime]:
    end = tehran_today() + timedelta(days=1)
    return at_tehran_time(end - timedelta(days=days), time.min), at_tehran_time(end, time.min)


def validate_deadline(due_on: date | None) -> None:
    if due_on is not None:
        today = tehran_today()
        if not today <= due_on <= today + _HORIZON:
            raise BadDeadlineError
