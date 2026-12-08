from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from core.errors import BadDeadlineError

_TEHRAN = ZoneInfo("Asia/Tehran")
_HORIZON = timedelta(days=60)


def agenda_bounds(start: date) -> tuple[datetime, datetime, datetime]:
    if not 2 <= start.year <= 9998:
        raise BadDeadlineError
    end = start + timedelta(days=7)
    return (
        datetime.combine(start - _HORIZON, time.min, tzinfo=_TEHRAN),
        datetime.combine(start, time.min, tzinfo=_TEHRAN),
        datetime.combine(end, time.min, tzinfo=_TEHRAN),
    )


def tehran_today() -> date:
    return timezone.localdate(timezone=_TEHRAN)


def validate_deadline(due_on: date | None) -> None:
    if due_on is not None:
        today = tehran_today()
        if not today <= due_on <= today + _HORIZON:
            raise BadDeadlineError
