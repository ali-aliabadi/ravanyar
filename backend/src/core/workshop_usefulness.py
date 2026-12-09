"""A sealed usefulness tally, separate from the attendee's private rating."""

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from struct import pack, unpack
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import workshops
from core.access import handout_workshop_seats
from core.crypto import aad, blind_index, decrypt, encrypt
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Role, Workshop, WorkshopRegistration, WorkshopUsefulnessReceipt
from core.verification import require_role

VERSION = "workshop-usefulness-draft-1"
WINDOW = timedelta(days=7)
MIN_GROUP = 5


@dataclass(frozen=True)
class State:
    version: str
    open: bool
    submitted: bool


class Band(StrEnum):
    COLLECTING = "collecting"
    SUPPRESSED = "suppressed"
    MOSTLY_HELPFUL = "mostly_helpful"
    MIXED = "mixed"
    MOSTLY_UNHELPFUL = "mostly_unhelpful"


def _finished() -> QuerySet[Workshop]:
    return (
        workshops.published()
        .filter(end_at__lte=timezone.now(), organizer__role=Role.THERAPIST)
        .only("end_at", "usefulness_tally_ct")
    )


def _attended(client: Account, identity: UUID, *, lock: bool = False) -> Workshop:
    require_role(client, Role.CLIENT)
    seats = handout_workshop_seats(client).filter(attended_at__isnull=False)
    options = _finished().filter(pk=identity, pk__in=seats.values("workshop_id"))
    if lock:
        options = options.select_for_update(of=("self",))
    workshop = options.first()
    if workshop is None:
        raise NotFoundError
    return workshop


def _location(workshop: Workshop) -> bytes:
    return aad("core_workshop", "usefulness_tally_ct", workshop.pk)


def _index(identity: UUID, client: Account) -> str:
    return blind_index(f"workshop-usefulness:{identity}:{client.pk}")


def _counts(workshop: Workshop) -> tuple[int, int]:
    if workshop.usefulness_tally_ct is None:
        return 0, 0
    raw = decrypt(settings.MASTER_KEY, _location(workshop), bytes(workshop.usefulness_tally_ct))
    yes, no = unpack(">QQ", raw)
    return int(yes), int(no)


def state(client: Account, identity: UUID) -> State:
    workshop = _attended(client, identity)
    submitted = WorkshopUsefulnessReceipt.objects.filter(
        workshop=workshop, receipt_index=_index(identity, client)
    ).exists()
    return State(VERSION, timezone.now() < workshop.end_at + WINDOW, submitted)


@transaction.atomic
def submit(client: Account, identity: UUID, version: str, helpful: bool) -> None:
    require_role(client, Role.CLIENT)
    if not Account.objects.select_for_update().filter(pk=client.pk, is_active=True).exists():
        raise NotFoundError
    workshop = _attended(client, identity, lock=True)
    if timezone.now() >= workshop.end_at + WINDOW:
        raise WrongStateError
    if version != VERSION:
        raise OutdatedVersionError
    _, created = WorkshopUsefulnessReceipt.objects.get_or_create(
        receipt_index=_index(identity, client), defaults={"workshop": workshop, "version": version}
    )
    if created:
        yes, no = _counts(workshop)
        totals = pack(">QQ", yes + int(helpful), no + int(not helpful))
        workshop.usefulness_tally_ct = encrypt(settings.MASTER_KEY, _location(workshop), totals)
        workshop.save(update_fields=["usefulness_tally_ct"])


def report(organizer: Account, identity: UUID) -> Band:
    require_role(organizer, Role.THERAPIST)
    workshop = _finished().filter(pk=identity, organizer=organizer).first()
    if workshop is None:
        raise NotFoundError
    if timezone.now() < workshop.end_at + WINDOW:
        return Band.COLLECTING
    yes, no = _counts(workshop)
    if min(yes, no) < MIN_GROUP:
        return Band.SUPPRESSED
    if yes * 5 >= (yes + no) * 3:
        return Band.MOSTLY_HELPFUL
    if no * 5 >= (yes + no) * 3:
        return Band.MOSTLY_UNHELPFUL
    return Band.MIXED


def forget(client: Account) -> None:
    identities = WorkshopRegistration.objects.filter(client=client).values_list(
        "workshop_id", flat=True
    )
    indexes = [_index(identity, client) for identity in identities]
    if indexes:
        WorkshopUsefulnessReceipt.objects.filter(receipt_index__in=indexes).delete()
