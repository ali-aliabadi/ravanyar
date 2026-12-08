"""Serialize private calendar events whose labels and identifiers are set by the app."""

from datetime import UTC, datetime


def _timestamp(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def private_event(
    *,
    uid: str,
    summary: str,
    product: str,
    created: datetime,
    start: datetime,
    end: datetime,
    reminder_minutes: int | None = None,
) -> str:
    alarm = (
        ()
        if reminder_minutes is None
        else (
            "BEGIN:VALARM",
            f"TRIGGER:-PT{reminder_minutes}M",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{summary}",
            "END:VALARM",
        )
    )
    return "\r\n".join(
        (
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            f"PRODID:-//{product}//EN",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{_timestamp(created)}",
            f"DTSTART:{_timestamp(start)}",
            f"DTEND:{_timestamp(end)}",
            f"SUMMARY:{summary}",
            "CLASS:PRIVATE",
            *alarm,
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        )
    )
