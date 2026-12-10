"""Serialize private calendar events whose labels and identifiers are set by the app."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal

type Frequency = Literal["DAILY", "WEEKLY"]


@dataclass(frozen=True)
class CalendarSlot:
    uid: str
    start: date
    end: datetime | None = None


def _timestamp(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def private_event(
    *,
    uid: str,
    summary: str,
    product: str,
    created: datetime,
    start: datetime,
    end: datetime | None = None,
    reminder_minutes: int | None = None,
    recurrence: tuple[Frequency, int] | None = None,
) -> str:
    slot = CalendarSlot(uid, start, end)
    return _calendar(product, _event(slot, summary, created, reminder_minutes, recurrence))


def private_schedule(
    *,
    product: str,
    summary: str,
    created: datetime,
    slots: Iterable[CalendarSlot],
    reminder_minutes: int | None = None,
) -> str:
    events: list[str] = []
    for slot in slots:
        events.extend(_event(slot, summary, created, reminder_minutes))
    return _calendar(product, events)


def _event(
    slot: CalendarSlot,
    summary: str,
    created: datetime,
    reminder_minutes: int | None,
    recurrence: tuple[Frequency, int] | None = None,
) -> tuple[str, ...]:
    alarm = (
        ()
        if reminder_minutes is None
        else (
            "BEGIN:VALARM",
            f"TRIGGER:-PT{reminder_minutes}M" if reminder_minutes else "TRIGGER:PT0S",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{summary}",
            "END:VALARM",
        )
    )
    end_line = (f"DTEND:{_timestamp(slot.end)}",) if slot.end is not None else ()
    rule = (f"RRULE:FREQ={recurrence[0]};COUNT={recurrence[1]}",) if recurrence else ()
    start = (
        f"DTSTART:{_timestamp(slot.start)}"
        if isinstance(slot.start, datetime)
        else f"DTSTART;VALUE=DATE:{slot.start:%Y%m%d}"
    )
    free = () if isinstance(slot.start, datetime) else ("TRANSP:TRANSPARENT",)
    return (
        "BEGIN:VEVENT",
        f"UID:{slot.uid}",
        f"DTSTAMP:{_timestamp(created)}",
        start,
        *end_line,
        *rule,
        f"SUMMARY:{summary}",
        "CLASS:PRIVATE",
        *free,
        *alarm,
        "END:VEVENT",
    )


def _calendar(product: str, events: Iterable[str]) -> str:
    return "\r\n".join(
        (
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            f"PRODID:-//{product}//EN",
            *events,
            "END:VCALENDAR",
            "",
        )
    )
