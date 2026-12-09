"""Free workshop seat reservations without sharing attendee information."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import Count, QuerySet
from django.utils import timezone

from core import workshop_payment_cancellations, workshops
from core.access import active_workshop_seats, handout_workshop_seats
from core.calendar_files import private_event
from core.errors import NotFoundError, OutdatedVersionError, WorkshopFullError, WrongStateError
from core.models import Account, Review, Role, Workshop, WorkshopRegistration
from core.models.workshop import DISCUSSION_CLEARED
from core.verification import require_role

PARTICIPATION_VERSION = "workshop-rules-draft-1"
PARTICIPATION_RULES = (
    "کارگاه برای یادگیری گروهی است. اطلاعات شخصی دیگر شرکت‌کنندگان را محرمانه نگه دارید. "
    "ضبط یا انتشار اطلاعات شخصی دیگران به رضایت جداگانه نیاز دارد."
)


def participation_rules(client: Account) -> tuple[str, str]:
    require_role(client, Role.CLIENT)
    return PARTICIPATION_VERSION, PARTICIPATION_RULES


class State(StrEnum):
    RESERVED = "reserved"
    CANCELLED = "cancelled"
    WITHDRAWN = "withdrawn"


class HistoryView(StrEnum):
    ACTIVE = "active"
    ATTENDED = "attended"


def state(seat: WorkshopRegistration) -> State:
    if seat.cancelled_at is not None:
        return State.CANCELLED
    organizer = seat.workshop.organizer
    profile = getattr(organizer, "therapist_profile", None)
    if (
        seat.workshop.published_at is None
        or not organizer.is_active
        or profile is None
        or profile.status != Review.APPROVED
    ):
        return State.WITHDRAWN
    return State.RESERVED


def history(owner: Account, view: HistoryView | None = None) -> QuerySet[WorkshopRegistration]:
    require_role(owner, Role.CLIENT)
    rows = WorkshopRegistration.objects.filter(client=owner, client__is_active=True)
    if view == HistoryView.ACTIVE:
        rows = rows.filter(pk__in=active_workshop_seats(owner).values("pk"))
    elif view == HistoryView.ATTENDED:
        attended = handout_workshop_seats(owner).filter(
            attended_at__isnull=False, workshop__end_at__lte=timezone.now()
        )
        rows = rows.filter(pk__in=attended.values("pk"))
    return (
        rows.select_related("workshop__organizer__therapist_profile")
        .defer(
            "workshop__instructions_ct",
            "workshop__handout_ct",
            "workshop__discussion_recap_ct",
            "workshop__breakout_ct",
            "code_ct",
            "code_index",
            "feedback_ct",
            "roster_name_ct",
            "discussion_topic_ct",
            "discussion_topic_index",
        )
        .order_by("-registered_at", "-id")
    )


def next_start(owner: Account) -> datetime | None:
    require_role(owner, Role.CLIENT)
    return (
        active_workshop_seats(owner)
        .filter(workshop__start_at__gt=timezone.now())
        .order_by("workshop__start_at")
        .values_list("workshop__start_at", flat=True)
        .first()
    )


def calendar(owner: Account, identity: UUID, minutes_before: int = 30) -> str:
    seat = history(owner).filter(workshop_id=identity).first()
    if seat is None:
        raise NotFoundError
    workshop = seat.workshop
    now = timezone.now()
    if state(seat) != State.RESERVED or workshop.start_at <= now:
        raise WrongStateError
    return private_event(
        uid=f"{seat.pk}@workshop.invalid",
        summary="Workshop",
        product="Workshop Calendar",
        created=now,
        start=workshop.start_at,
        end=workshop.end_at,
        reminder_minutes=minutes_before,
    )


def _group(workshop: Workshop) -> int | None:
    if workshop.group_size is None:
        return None
    full_groups = set(
        workshop.registrations.filter(cancelled_at=None, group_number__isnull=False)
        .values("group_number")
        .annotate(seats=Count("pk"))
        .filter(seats__gte=workshop.group_size)
        .values_list("group_number", flat=True)
    )
    return next(group for group in range(1, workshop.capacity + 1) if group not in full_groups)


@transaction.atomic
def reserve(client: Account, identity: UUID, version: str | None) -> None:
    require_role(client, Role.CLIENT)
    if not Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first():
        raise NotFoundError
    workshop = workshops.available().select_for_update(of=("self",)).filter(pk=identity).first()
    if workshop is None or workshop.start_at <= timezone.now():
        raise NotFoundError
    seat = workshop.registrations.filter(client=client).first()
    if seat is not None and seat.cancelled_at is None:
        return
    if workshop.price_rial is not None:
        raise WrongStateError
    if version != PARTICIPATION_VERSION:
        raise OutdatedVersionError
    if workshop.registrations.filter(cancelled_at=None).count() >= workshop.capacity:
        raise WorkshopFullError
    confirm_locked(workshop, client, seat, timezone.now(), version)


def confirm_locked(
    workshop: Workshop,
    client: Account,
    seat: WorkshopRegistration | None,
    accepted: datetime,
    version: str,
) -> None:
    group_number = _group(workshop)
    if seat is None:
        WorkshopRegistration.objects.create(
            workshop=workshop,
            client=client,
            participation_version=version,
            participation_at=accepted,
            group_number=group_number,
        )
    else:
        seat.cancelled_at = None
        seat.registered_at = timezone.now()
        seat.participation_version = version
        seat.participation_at = accepted
        seat.group_number = group_number
        seat.save(
            update_fields=[
                "cancelled_at",
                "registered_at",
                "participation_version",
                "participation_at",
                "group_number",
            ]
        )


@transaction.atomic
def cancel(client: Account, identity: UUID) -> None:
    require_role(client, Role.CLIENT)
    workshop = Workshop.objects.select_for_update().filter(pk=identity).first()
    if workshop is None:
        raise NotFoundError
    seat = workshop.registrations.filter(client=client, client__is_active=True).first()
    if seat is None:
        raise NotFoundError
    if seat.cancelled_at is not None:
        return
    now = timezone.now()
    if workshop.start_at <= now or workshop.published_at is None:
        raise WrongStateError
    workshop_payment_cancellations.record_locked(workshop, now, client.pk)
    WorkshopRegistration.objects.filter(pk=seat.pk).update(
        cancelled_at=now,
        group_number=None,
        roster_name_ct=None,
        roster_version="",
        roster_shared_at=None,
        **DISCUSSION_CLEARED,
    )
