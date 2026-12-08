"""Registration-bound attendance codes for a running workshop."""

from dataclasses import dataclass
from datetime import datetime
from secrets import token_hex
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import workshops
from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError
from core.models import Account, Purpose, Role, Workshop, WorkshopRegistration
from core.verification import require_role


@dataclass(frozen=True)
class Certificate:
    title: str
    start_at: datetime
    attended_at: datetime
    reference: str


def _running(identity: UUID, organizer: Account | None = None) -> Workshop:
    now = timezone.now()
    rows = workshops.published().filter(pk=identity, start_at__lte=now, end_at__gt=now)
    if organizer is not None:
        rows = rows.filter(organizer=organizer)
    workshop = rows.select_for_update(of=("self",)).first()
    if workshop is None or workshop.end_at <= timezone.now():
        raise NotFoundError
    return workshop


def _index(workshop_id: UUID, code: str) -> str:
    return blind_index(f"workshop-attendance:{workshop_id}:{code}")


def _seats(workshop: Workshop) -> QuerySet[WorkshopRegistration]:
    return workshop.registrations.filter(cancelled_at=None, client__is_active=True)


@transaction.atomic
def issue(client: Account, identity: UUID) -> str:
    require_role(client, Role.CLIENT)
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    workshop = _running(identity)
    seat = _seats(workshop).filter(client=owner).first()
    if seat is None:
        raise NotFoundError
    # Each participant key has at most one registration for this workshop.
    location = aad("core_workshopregistration", "attendance_code", workshop.pk)
    if seat.code_ct is not None:
        grant = authorize(client, owner, Purpose.WORKSHOP_ATTENDANCE)
        return unseal(grant, owner, location, bytes(seat.code_ct)).decode()
    code = token_hex(8).upper()
    seat.code_ct = seal(owner, location, code.encode())
    seat.code_index = _index(workshop.pk, code)
    seat.save(update_fields=["code_ct", "code_index"])
    return code


@transaction.atomic
def mark(organizer: Account, identity: UUID, code: str) -> None:
    require_role(organizer, Role.THERAPIST)
    workshop = _running(identity, organizer)
    match = _seats(workshop).filter(code_index=_index(workshop.pk, code))
    updated = match.filter(attended_at=None).update(attended_at=timezone.now())
    if not updated and not match.exists():
        raise NotFoundError


def completed_seat(client: Account, identity: UUID) -> WorkshopRegistration:
    require_role(client, Role.CLIENT)
    seat = (
        WorkshopRegistration.objects.filter(
            workshop_id=identity,
            client=client,
            client__is_active=True,
            attended_at__isnull=False,
            cancelled_at=None,
            workshop__end_at__lte=timezone.now(),
        )
        .select_related("workshop")
        .defer("code_ct", "code_index", "workshop__instructions_ct", "workshop__handout_ct")
        .first()
    )
    if seat is None:
        raise NotFoundError
    return seat


def certificate(client: Account, identity: UUID) -> Certificate:
    seat = completed_seat(client, identity)
    assert seat.attended_at is not None
    authorize(client, client, Purpose.WORKSHOP_ATTENDANCE)
    code = blind_index(f"workshop-certificate:{identity}:{seat.pk}")[:24].upper()
    return Certificate(seat.workshop.title, seat.workshop.start_at, seat.attended_at, code)
