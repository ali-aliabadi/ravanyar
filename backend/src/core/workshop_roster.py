"""Per-workshop display-name consent, separate from seat reservation."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.access import active_workshop_seats, authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError
from core.models import Account, Purpose, Role, Workshop, WorkshopRegistration
from core.verification import require_role

NOTICE_VERSION = "workshop-roster-draft-1"


@dataclass(frozen=True)
class Consent:
    can_share: bool
    display_name: str | None = None
    shared_at: datetime | None = None
    notice_version: str = NOTICE_VERSION


def _location(seat: WorkshopRegistration) -> bytes:
    return aad("core_workshopregistration", "roster_name", UUID(int=seat.pk))


def _owned(client: Account, identity: UUID) -> QuerySet[WorkshopRegistration]:
    require_role(client, Role.CLIENT)
    return WorkshopRegistration.objects.filter(
        client=client, workshop_id=identity, client__is_active=True
    )


def consent(client: Account, identity: UUID) -> Consent:
    seat = _owned(client, identity).select_related("client").first()
    if seat is None:
        raise NotFoundError
    eligible = active_workshop_seats(client).filter(pk=seat.pk).exists()
    if seat.roster_name_ct is None or seat.roster_version != NOTICE_VERSION:
        return Consent(eligible)
    grant = authorize(client, seat.client, Purpose.WORKSHOP_ROSTER)
    name = unseal(grant, seat.client, _location(seat), bytes(seat.roster_name_ct)).decode()
    return Consent(eligible, name, seat.roster_shared_at)


@transaction.atomic
def share(client: Account, identity: UUID, version: str, display_name: str) -> None:
    require_role(client, Role.CLIENT)
    if version != NOTICE_VERSION:
        raise OutdatedVersionError
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None or not Workshop.objects.select_for_update().filter(pk=identity).exists():
        raise NotFoundError
    seat = active_workshop_seats(owner).filter(workshop_id=identity).first()
    if seat is None:
        raise NotFoundError
    seat.roster_name_ct = seal(owner, _location(seat), display_name.encode())
    seat.roster_version = version
    seat.roster_shared_at = timezone.now()
    seat.save(update_fields=["roster_name_ct", "roster_version", "roster_shared_at"])


def withdraw(client: Account, identity: UUID) -> None:
    if not _owned(client, identity).update(
        roster_name_ct=None, roster_version="", roster_shared_at=None
    ):
        raise NotFoundError
