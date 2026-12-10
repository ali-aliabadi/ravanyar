"""One read-only iCalendar credential per consenting client."""

import re
from secrets import token_urlsafe

from django.db import transaction
from django.utils import timezone

from core import exercises, planner
from core.calendar_files import CalendarSlot, private_schedule
from core.crypto import blind_index
from core.errors import AccessDeniedError, OutdatedVersionError
from core.models import Account, PlannerSubscription, Role
from core.planner_dates import agenda_bounds, tehran_today
from core.services import has_current_consent
from core.verification import require_role

VERSION = "planner-calendar-1"
USERNAME = "planner"
_WINDOW_DAYS = 30


def active(owner: Account) -> bool:
    require_role(owner, Role.CLIENT)
    return PlannerSubscription.objects.filter(owner=owner, version=VERSION).exists()


@transaction.atomic
def rotate(owner: Account, version: str) -> str:
    require_role(owner, Role.CLIENT)
    if version != VERSION:
        raise OutdatedVersionError
    if not Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first():
        raise AccessDeniedError
    if not has_current_consent(owner):
        raise AccessDeniedError
    password = token_urlsafe(32)
    PlannerSubscription.objects.update_or_create(
        owner=owner,
        defaults={
            "password_index": blind_index(f"planner-calendar:{password}"),
            "version": version,
            "granted_at": timezone.now(),
        },
    )
    return password


@transaction.atomic
def revoke(owner: Account) -> None:
    require_role(owner, Role.CLIENT)
    Account.objects.select_for_update().get(pk=owner.pk)
    planner.forget_subscription(owner)


@transaction.atomic
def feed(username: str, password: str) -> str | None:
    if username != USERNAME or not re.fullmatch(r"[A-Za-z0-9_-]{43}", password):
        return None
    subscription = (
        PlannerSubscription.objects.select_related("owner")
        .filter(
            password_index=blind_index(f"planner-calendar:{password}"),
            version=VERSION,
            owner__is_active=True,
            owner__role=Role.CLIENT,
        )
        .first()
    )
    if subscription is None or not has_current_consent(subscription.owner):
        return None
    earliest, start, end = agenda_bounds(tehran_today(), days=_WINDOW_DAYS)
    dates = planner.pending_dates(subscription.owner, start.date(), end.date())
    dates.update(
        item.due_on
        for item in exercises.deadlines(subscription.owner, earliest, start, end)
        if not item.complete
    )
    return private_schedule(
        product="Planner Calendar",
        summary="Planner reminder",
        created=subscription.granted_at,
        slots=[
            CalendarSlot(
                blind_index(f"planner-event:{subscription.pk}:{day}")[:32] + "@planner.invalid", day
            )
            for day in sorted(dates)
        ],
    )
