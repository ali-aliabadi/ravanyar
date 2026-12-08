from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from core.errors import BadDeadlineError

_TEHRAN = ZoneInfo("Asia/Tehran")
_HORIZON = timedelta(days=60)


def tehran_today() -> date:
    return timezone.localdate(timezone=_TEHRAN)


def validate_deadline(due_on: date | None) -> None:
    if due_on is not None:
        today = tehran_today()
        if not today <= due_on <= today + _HORIZON:
            raise BadDeadlineError
