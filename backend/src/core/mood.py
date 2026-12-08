"""SPEC-0030: one private mood selection per day."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError
from core.models import Account, MoodCheckIn, Purpose, Role
from core.planner_dates import tehran_today
from core.verification import require_role

_WINDOW = 14


class Label(StrEnum):
    CALM = "calm"
    HOPEFUL = "hopeful"
    TIRED = "tired"
    LOW = "low"
    ANXIOUS = "anxious"


@dataclass(frozen=True)
class CheckIn:
    day: date
    label: Label


def _index(owner: Account, day: date) -> str:
    return blind_index(f"journal-mood-day:{owner.pk}:{day.isoformat()}")


def recent(owner: Account, ending: date | None) -> tuple[date, date, list[CheckIn]]:
    require_role(owner, Role.CLIENT)
    today = tehran_today()
    end = min(ending, today) if ending is not None else today
    last = end.toordinal()
    days = [date.fromordinal(day) for day in range(max(1, last - _WINDOW + 1), last + 1)]
    by_index = {_index(owner, day): day for day in days}
    rows = list(MoodCheckIn.objects.filter(owner=owner, day_index__in=by_index))
    if not rows:
        return today, end, []
    grant = authorize(owner, owner, Purpose.JOURNAL)
    result = [
        CheckIn(
            by_index[row.day_index],
            Label(
                unseal(
                    grant, owner, aad("core_moodcheckin", "label", row.pk), bytes(row.label_ct)
                ).decode()
            ),
        )
        for row in rows
    ]
    return today, end, sorted(result, key=lambda item: item.day, reverse=True)


@transaction.atomic
def save(owner: Account, label: Label) -> None:
    require_role(owner, Role.CLIENT)
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    index = _index(client, tehran_today())
    row = MoodCheckIn.objects.select_for_update().filter(owner=client, day_index=index).first()
    if row is None:
        row = MoodCheckIn(owner=client, day_index=index)
    row.label_ct = seal(client, aad("core_moodcheckin", "label", row.pk), label.encode())
    row.save()


def delete(owner: Account, day: date) -> None:
    require_role(owner, Role.CLIENT)
    removed, _ = MoodCheckIn.objects.filter(owner=owner, day_index=_index(owner, day)).delete()
    if not removed:
        raise NotFoundError
