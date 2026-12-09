"""Appointment issue reports with one private submission per participant."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.access import authorize, seal, unseal
from core.booking import OPENS, SESSION, participant
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import (
    Account,
    AppointmentTechnicalReport,
    Booking,
    BookingStatus,
    Party,
    Purpose,
    Role,
)
from core.verification import require_role

WINDOW = timedelta(days=30)


class Category(StrEnum):
    AUDIO = "audio"
    VIDEO = "video"
    CONNECTION = "connection"
    JOIN = "join"
    OTHER_TECHNICAL = "other_technical"
    SCHEDULING = "scheduling"
    LATE_START = "late_start"
    MISSED_SESSION = "missed_session"


@dataclass(frozen=True)
class Report:
    can_submit: bool
    category: Category | None = None
    submitted_at: datetime | None = None
    shared_at: datetime | None = None
    reviewed_at: datetime | None = None
    review_version: str = AppointmentTechnicalReport.REVIEW_VERSION
    can_report_missed: bool = False
    scheduling_only: bool = False


@dataclass(frozen=True)
class ReviewItem:
    id: UUID
    category: Category
    shared_at: datetime


def _location(row: AppointmentTechnicalReport) -> bytes:
    return aad("core_appointmenttechnicalreport", "category", row.pk)


def _category(actor: Account, row: AppointmentTechnicalReport) -> Category:
    grant = authorize(actor, row.reporter, Purpose.APPOINTMENT_SUPPORT, resource=row.pk)
    value = unseal(grant, row.reporter, _location(row), bytes(row.category_ct)).decode()
    return Category(value)


def _owned(actor: Account, booking: Booking) -> QuerySet[AppointmentTechnicalReport]:
    return AppointmentTechnicalReport.objects.select_related("reporter").filter(
        booking=booking, reporter=actor, reporter__is_active=True
    )


def _window(booking: Booking, now: datetime) -> bool:
    start = booking.slot.start_at
    return booking.status == BookingStatus.BOOKED and start - OPENS <= now < start + WINDOW


def _change_window(booking: Booking, party: Party, now: datetime) -> bool:
    changed = booking.cancelled_at
    return (
        party == Party.CLIENT
        and booking.status in (BookingStatus.CANCELLED, BookingStatus.MOVED)
        and changed is not None
        and changed <= now < changed + WINDOW
    )


def read(actor: Account, booking_id: UUID) -> Report:
    booking, party = participant(actor, booking_id)
    now = timezone.now()
    active = booking.client.is_active and booking.slot.therapist.is_active
    booked = active and _window(booking, now)
    scheduling_only = active and _change_window(booking, party, now)
    can_submit = booked or scheduling_only
    can_report_missed = booked and now >= booking.slot.start_at + SESSION
    row = _owned(actor, booking).first()
    if row is None:
        return Report(
            can_submit, can_report_missed=can_report_missed, scheduling_only=scheduling_only
        )
    current = row.review_version == AppointmentTechnicalReport.REVIEW_VERSION
    return Report(
        can_submit,
        _category(actor, row),
        row.submitted_at,
        row.shared_at if current else None,
        row.reviewed_at if current else None,
        can_report_missed=can_report_missed,
        scheduling_only=scheduling_only,
    )


@transaction.atomic
def submit(actor: Account, booking_id: UUID, category: Category) -> None:
    booking, _ = participant(actor, booking_id)
    active = {
        account.pk: account
        for account in Account.objects.select_for_update()
        .filter(pk__in=(booking.client_id, booking.slot.therapist_id), is_active=True)
        .order_by("pk")
    }
    if len(active) != 2:
        raise NotFoundError
    booking, party = participant(actor, booking_id, lock=True)
    now = timezone.now()
    missed_too_early = category == Category.MISSED_SESSION and now < booking.slot.start_at + SESSION
    during_appointment = _window(booking, now) and not missed_too_early
    after_change = category == Category.SCHEDULING and _change_window(booking, party, now)
    if not (during_appointment or after_change):
        raise WrongStateError
    owner = active[actor.pk]
    row = _owned(owner, booking).select_for_update(of=("self",)).first()
    if row is None:
        row = AppointmentTechnicalReport(booking=booking, reporter=owner)
    elif _category(owner, row) == category:
        return
    row.category_ct = seal(owner, _location(row), category.value.encode())
    row.review_version = ""
    row.review_id = None
    row.shared_at = row.reviewed_at = None
    row.save()


def withdraw(actor: Account, booking_id: UUID) -> None:
    booking, _ = participant(actor, booking_id)
    AppointmentTechnicalReport.objects.filter(booking=booking, reporter=actor).delete()


@transaction.atomic
def share_for_review(actor: Account, booking_id: UUID, version: str, category: Category) -> None:
    if version != AppointmentTechnicalReport.REVIEW_VERSION:
        raise OutdatedVersionError
    booking, _ = participant(actor, booking_id)
    row = _owned(actor, booking).select_for_update(of=("self",)).first()
    if row is None:
        raise NotFoundError
    if _category(actor, row) != category:
        raise WrongStateError
    if row.review_version == version and row.shared_at is not None:
        return
    row.review_version = version
    row.review_id = uuid4()
    row.shared_at = timezone.now()
    row.reviewed_at = None
    row.save(update_fields=["review_version", "review_id", "shared_at", "reviewed_at"])


def withdraw_review(actor: Account, booking_id: UUID) -> None:
    booking, _ = participant(actor, booking_id)
    _owned(actor, booking).update(
        review_version="", review_id=None, shared_at=None, reviewed_at=None
    )


def _shared() -> QuerySet[AppointmentTechnicalReport]:
    return AppointmentTechnicalReport.objects.filter(
        review_id__isnull=False,
        shared_at__isnull=False,
        reporter__is_active=True,
        review_version=AppointmentTechnicalReport.REVIEW_VERSION,
    )


@transaction.atomic
def review_queue(admin: Account, number: int) -> tuple[list[ReviewItem], int]:
    require_role(admin, Role.ADMIN)
    rows = (
        _shared()
        .filter(reviewed_at=None)
        .select_related("reporter")
        .select_for_update(of=("self",))
        .order_by("shared_at", "id")
    )
    page = Paginator(rows, 20).get_page(number)
    items = [
        ReviewItem(row.review_id, _category(admin, row), row.shared_at)
        for row in page.object_list
        if row.review_id is not None and row.shared_at is not None
    ]
    return items, page.paginator.count


def acknowledge(admin: Account, review_id: UUID) -> None:
    require_role(admin, Role.ADMIN)
    if (
        not _shared()
        .filter(review_id=review_id)
        .update(reviewed_at=Coalesce("reviewed_at", timezone.now()))
    ):
        raise NotFoundError


def forget(account: Account) -> None:
    AppointmentTechnicalReport.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
