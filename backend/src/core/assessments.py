"""Clinician-confirmed assessment results linked to completed appointments."""

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime
from typing import NotRequired, TypedDict
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, QuerySet

from core.access import Grant, authorize, seal, unseal
from core.crypto import aad
from core.editorial_resources import catalog, require_published
from core.errors import BadAssessmentDateError, NotFoundError
from core.exercises import finished_session
from core.models import Account, AssessmentResult, Booking, Purpose, Role
from core.planner_dates import tehran_today
from core.resources import Resource, ResourceId
from core.verification import require_role

CAREER_INSTRUMENT = "O*NET Interest Profiler Short Form"
CAREER_EDITION = "Paper v1"
OPTIONAL_FIELDS = {"resource_id", "professional", "career_interest_scores"}


@dataclass(frozen=True)
class CareerScores:
    realistic: int
    investigative: int
    artistic: int
    social: int
    enterprising: int
    conventional: int


class AssessmentPayload(TypedDict):
    instrument: str
    instrument_version: NotRequired[str]
    assessed_on: str
    result: str
    resource_id: NotRequired[str]
    reported_scores: NotRequired[str]
    professional_interpretation: NotRequired[str]
    career_interest_scores: NotRequired[dict[str, int]]


@dataclass(frozen=True)
class Result:
    instrument: str
    assessed_on: date
    result: str
    instrument_version: str = ""
    resource: Resource | None = None
    career_interest_scores: CareerScores | None = None


@dataclass(frozen=True)
class ProfessionalReport:
    scores: str
    interpretation: str


@dataclass(frozen=True)
class AppointmentResult:
    start_at: datetime
    assessment: Result | None
    professional: ProfessionalReport | None = None


def _location(row: AssessmentResult) -> bytes:
    return aad("core_assessmentresult", "payload", row.pk)


def _payload(grant: Grant, owner: Account, row: AssessmentResult) -> AssessmentPayload:
    payload: AssessmentPayload = json.loads(
        unseal(grant, owner, _location(row), bytes(row.payload_ct))
    )
    return payload


def _result(payload: AssessmentPayload, resources: dict[str, Resource]) -> Result:
    scores = payload.get("career_interest_scores")
    return Result(
        payload["instrument"],
        date.fromisoformat(payload["assessed_on"]),
        payload["result"],
        payload.get("instrument_version", ""),
        resources.get(payload.get("resource_id", "")),
        CareerScores(**scores) if scores is not None else None,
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
def save(
    therapist: Account,
    booking_id: UUID,
    result: Result,
    *,
    resource_id: ResourceId | None,
    professional: ProfessionalReport | None,
    fields_to_update: set[str],
) -> None:
    booking = _lock_appointment(therapist, booking_id)
    if result.assessed_on > tehran_today():
        raise BadAssessmentDateError
    existing = AssessmentResult.objects.filter(booking=booking).first()
    row = existing or AssessmentResult(booking=booking)
    payload: AssessmentPayload = {
        "instrument": result.instrument,
        "assessed_on": result.assessed_on.isoformat(),
        "result": result.result,
        "instrument_version": result.instrument_version,
    }
    previous = None
    if existing is not None and not fields_to_update >= OPTIONAL_FIELDS:
        grant = authorize(therapist, booking.client, Purpose.ASSESSMENT, resource=booking.pk)
        previous = _payload(grant, booking.client, existing)
    if resource_id is not None:
        require_published(resource_id)
        payload["resource_id"] = resource_id
    elif "resource_id" not in fields_to_update and previous and previous.get("resource_id"):
        payload["resource_id"] = previous["resource_id"]
    if professional is not None and (professional.scores or professional.interpretation):
        payload["reported_scores"] = professional.scores
        payload["professional_interpretation"] = professional.interpretation
    elif "professional" not in fields_to_update and previous:
        if "reported_scores" in previous:
            payload["reported_scores"] = previous["reported_scores"]
        if "professional_interpretation" in previous:
            payload["professional_interpretation"] = previous["professional_interpretation"]
    if result.career_interest_scores is not None:
        payload["career_interest_scores"] = asdict(result.career_interest_scores)
    elif (
        "career_interest_scores" not in fields_to_update
        and previous
        and previous["instrument"] == result.instrument
        and previous.get("instrument_version", "") == result.instrument_version
        and "career_interest_scores" in previous
    ):
        payload["career_interest_scores"] = previous["career_interest_scores"]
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
    resources = {str(resource.id): resource for resource in catalog()}
    payload = _payload(grant, booking.client, row)
    scores = payload.get("reported_scores", "")
    interpretation = payload.get("professional_interpretation", "")
    professional = ProfessionalReport(scores, interpretation) if scores or interpretation else None
    return AppointmentResult(booking.slot.start_at, _result(payload, resources), professional)


def _client_results(client: Account) -> QuerySet[AssessmentResult]:
    require_role(client, Role.CLIENT)
    return AssessmentResult.objects.filter(booking__client=client, booking__client__is_active=True)


def read_for_client(client: Account, identity: UUID) -> Result:
    row = _client_results(client).filter(pk=identity).first()
    if row is None:
        raise NotFoundError
    grant = authorize(client, client, Purpose.ASSESSMENT)
    resources = {str(resource.id): resource for resource in catalog()}
    return _result(_payload(grant, client, row), resources)


def for_client(client: Account, page: int) -> tuple[list[Result], int]:
    rows = _client_results(client)
    pages = Paginator(rows.order_by("-created_at", "-id"), 20)
    selected = list(pages.get_page(page))
    if not selected:
        return [], pages.count
    grant = authorize(client, client, Purpose.ASSESSMENT)
    resources = {str(resource.id): resource for resource in catalog()}
    return [_result(_payload(grant, client, row), resources) for row in selected], pages.count


def forget(account: Account) -> None:
    AssessmentResult.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
