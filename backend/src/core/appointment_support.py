"""Technical appointment reports with one private submission per participant."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.access import authorize, seal, unseal
from core.booking import OPENS, participant
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, AppointmentTechnicalReport, Booking, BookingStatus, Purpose

WINDOW = timedelta(days=30)


class Category(StrEnum):
    AUDIO = "audio"
    VIDEO = "video"
    CONNECTION = "connection"
    JOIN = "join"
    OTHER_TECHNICAL = "other_technical"


@dataclass(frozen=True)
class Report:
    can_submit: bool
    category: Category | None = None
    submitted_at: datetime | None = None


def _location(row: AppointmentTechnicalReport) -> bytes:
    return aad("core_appointmenttechnicalreport", "category", row.pk)


def _window(booking: Booking) -> bool:
    start = booking.slot.start_at
    return start - OPENS <= timezone.now() < start + WINDOW


def read(actor: Account, booking_id: UUID) -> Report:
    booking, _ = participant(actor, booking_id)
    can_submit = (
        booking.status == BookingStatus.BOOKED
        and booking.client.is_active
        and booking.slot.therapist.is_active
        and _window(booking)
    )
    row = (
        AppointmentTechnicalReport.objects.select_related("reporter")
        .filter(booking=booking, reporter=actor, reporter__is_active=True)
        .first()
    )
    if row is None:
        return Report(can_submit)
    grant = authorize(actor, row.reporter, Purpose.APPOINTMENT_SUPPORT)
    category = unseal(grant, row.reporter, _location(row), bytes(row.category_ct)).decode()
    return Report(can_submit, Category(category), row.submitted_at)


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
    if not _window(booking):
        raise WrongStateError
    if not (
        Booking.objects.select_for_update()
        .filter(pk=booking.pk, status=BookingStatus.BOOKED)
        .exists()
    ):
        raise WrongStateError
    owner = active[actor.pk]
    row = AppointmentTechnicalReport.objects.filter(booking=booking, reporter=owner).first()
    if row is None:
        row = AppointmentTechnicalReport(booking=booking, reporter=owner)
    row.category_ct = seal(owner, _location(row), category.value.encode())
    row.save()


def withdraw(actor: Account, booking_id: UUID) -> None:
    booking, _ = participant(actor, booking_id)
    AppointmentTechnicalReport.objects.filter(booking=booking, reporter=actor).delete()


def forget(account: Account) -> None:
    AppointmentTechnicalReport.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
