"""Clinician-confirmed assessment results linked to completed appointments."""

import json
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q

from core.access import Grant, authorize, seal, unseal
from core.crypto import aad
from core.errors import BadAssessmentDateError, NotFoundError
from core.exercises import finished_session
from core.models import Account, AssessmentResult, Booking, Purpose, Role
from core.planner_dates import tehran_today
from core.verification import require_role


@dataclass(frozen=True)
class Result:
    instrument: str
    assessed_on: date
    result: str
    instrument_version: str = ""


@dataclass(frozen=True)
class AppointmentResult:
    start_at: datetime
    assessment: Result | None


def _location(row: AssessmentResult) -> bytes:
    return aad("core_assessmentresult", "payload", row.pk)


def _read(grant: Grant, owner: Account, row: AssessmentResult) -> Result:
    payload = json.loads(unseal(grant, owner, _location(row), bytes(row.payload_ct)))
    return Result(
        payload["instrument"],
        date.fromisoformat(payload["assessed_on"]),
        payload["result"],
        payload.get("instrument_version", ""),
    )


def _lock_appointment(therapist: Account, booking_id: UUID) -> Booking:
    booking = finished_session(therapist, booking_id)
    locked = set(
        Account.objects.select_for_update()
        .filter(pk__in=(therapist.pk, booking.client_id), is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if len(locked) != 2:
        raise NotFoundError
    return finished_session(therapist, booking_id)


@transaction.atomic
def save(therapist: Account, booking_id: UUID, result: Result) -> None:
    booking = _lock_appointment(therapist, booking_id)
    if result.assessed_on > tehran_today():
        raise BadAssessmentDateError
    row = AssessmentResult.objects.filter(booking=booking).first() or AssessmentResult(
        booking=booking
    )
    payload = {
        "instrument": result.instrument,
        "assessed_on": result.assessed_on.isoformat(),
        "result": result.result,
        "instrument_version": result.instrument_version,
    }
    row.payload_ct = seal(
        booking.client, _location(row), json.dumps(payload, ensure_ascii=False).encode()
    )
    row.save()


@transaction.atomic
def remove(therapist: Account, booking_id: UUID) -> None:
    booking = _lock_appointment(therapist, booking_id)
    AssessmentResult.objects.filter(booking=booking).delete()


def for_appointment(therapist: Account, booking_id: UUID) -> AppointmentResult:
    booking = finished_session(therapist, booking_id)
    row = AssessmentResult.objects.filter(booking=booking).first()
    if row is None:
        return AppointmentResult(booking.slot.start_at, None)
    grant = authorize(therapist, booking.client, Purpose.ASSESSMENT, resource=booking.pk)
    return AppointmentResult(booking.slot.start_at, _read(grant, booking.client, row))


def for_client(client: Account, page: int) -> tuple[list[Result], int]:
    require_role(client, Role.CLIENT)
    rows = AssessmentResult.objects.filter(booking__client=client, booking__client__is_active=True)
    pages = Paginator(rows.order_by("-created_at", "-id"), 20)
    selected = list(pages.get_page(page))
    if not selected:
        return [], pages.count
    grant = authorize(client, client, Purpose.ASSESSMENT)
    return [_read(grant, client, row) for row in selected], pages.count


def forget(account: Account) -> None:
    AssessmentResult.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
