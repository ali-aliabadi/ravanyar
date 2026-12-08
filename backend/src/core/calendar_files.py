"""Serialize private calendar events whose labels and identifiers are set by the app."""

from datetime import UTC, datetime
from typing import Literal

type Frequency = Literal["DAILY", "WEEKLY"]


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
    end_line = (f"DTEND:{_timestamp(end)}",) if end is not None else ()
    rule = (f"RRULE:FREQ={recurrence[0]};COUNT={recurrence[1]}",) if recurrence else ()
    return "\r\n".join(
        (
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            f"PRODID:-//{product}//EN",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{_timestamp(created)}",
            f"DTSTART:{_timestamp(start)}",
            *end_line,
            *rule,
            f"SUMMARY:{summary}",
            "CLASS:PRIVATE",
            *alarm,
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        )
    )
