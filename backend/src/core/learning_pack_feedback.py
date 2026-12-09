"""Anonymous staging feedback for completed free lessons."""

from dataclasses import dataclass
from enum import StrEnum
from struct import pack, unpack
from uuid import UUID

from django.conf import settings
from django.db import transaction

from core import learning_pack_checkout, learning_packs
from core.crypto import aad, blind_index, decrypt, encrypt
from core.errors import NotFoundError, OutdatedVersionError
from core.models import (
    Account,
    LearningPack,
    LearningPackEdition,
    LearningPackFeedbackReceipt,
    Role,
)
from core.verification import require_role

VERSION = "free-lesson-feedback-draft-1"
TEST_PURCHASE_VERSION = "test-lesson-feedback-draft-1"
MIN_RESPONSE_GROUP = 5


@dataclass(frozen=True)
class State:
    edition: int
    version: str
    submitted: bool


class Band(StrEnum):
    COLLECTING = "collecting"
    SUPPRESSED = "suppressed"
    MOSTLY_HELPFUL = "mostly_helpful"
    MIXED = "mixed"
    MOSTLY_UNHELPFUL = "mostly_unhelpful"


@dataclass(frozen=True)
class Report:
    band: Band


def _current_pack(identity: UUID, *, free_access: bool, lock: bool) -> LearningPack:
    if not settings.PRELAUNCH:
        raise NotFoundError
    packs = LearningPack.objects.filter(
        pk=identity, published_at__isnull=False, free_access=free_access
    )
    if lock:
        packs = packs.select_for_update()
    current = packs.only("edition").first()
    if current is None:
        raise NotFoundError
    return current


def _edition(current: LearningPack) -> LearningPackEdition:
    edition = (
        LearningPackEdition.objects.filter(pack=current, number=current.edition)
        .only("pack_id", "number", "feedback_tally_ct")
        .first()
    )
    if edition is None:
        raise NotFoundError
    return edition


def _free_edition(client: Account, identity: UUID, *, lock: bool) -> LearningPackEdition:
    require_role(client, Role.CLIENT)
    current = _current_pack(identity, free_access=True, lock=lock)
    if not learning_packs.completed_free_lesson(client, identity, current.edition, lock=lock):
        raise NotFoundError
    return _edition(current)


def _test_edition(client: Account, identity: UUID, *, lock: bool) -> LearningPackEdition:
    offer = learning_pack_checkout.completed_test_offer(client, identity, lock=lock)
    current = _current_pack(offer.pack_id, free_access=False, lock=lock)
    if current.edition != offer.edition:
        raise NotFoundError
    return _edition(current)


def _location(edition: LearningPackEdition) -> bytes:
    return aad("core_learningpackedition", f"feedback_tally_ct:{edition.number}", edition.pack_id)


def _receipt(edition: LearningPackEdition, client: Account) -> str:
    return blind_index(f"free-lesson-feedback:{edition.pack_id}:{edition.number}:{client.pk}")


def counts(edition: LearningPackEdition) -> tuple[int, int]:
    if edition.feedback_tally_ct is None:
        return 0, 0
    values = decrypt(settings.MASTER_KEY, _location(edition), bytes(edition.feedback_tally_ct))
    helpful, unhelpful = unpack(">QQ", values)
    return int(helpful), int(unhelpful)


def _state(edition: LearningPackEdition, client: Account, version: str) -> State:
    submitted = LearningPackFeedbackReceipt.objects.filter(
        edition=edition, receipt_index=_receipt(edition, client)
    ).exists()
    return State(edition.number, version, submitted)


def state(client: Account, identity: UUID) -> State:
    return _state(_free_edition(client, identity, lock=False), client, VERSION)


def test_purchase_state(client: Account, identity: UUID) -> State:
    return _state(_test_edition(client, identity, lock=False), client, TEST_PURCHASE_VERSION)


def report(editor: Account, identity: UUID, number: int) -> Report:
    require_role(editor, Role.ADMIN)
    if not settings.PRELAUNCH:
        raise NotFoundError
    edition = (
        LearningPackEdition.objects.filter(pack_id=identity, number=number)
        .select_related("pack")
        .only("pack", "number", "feedback_tally_ct", "pack__published_at", "pack__edition")
        .first()
    )
    if edition is None:
        raise NotFoundError
    if edition.pack.published_at is not None and edition.pack.edition == edition.number:
        return Report(Band.COLLECTING)
    yes, no = counts(edition)
    if min(yes, no) < MIN_RESPONSE_GROUP:
        return Report(Band.SUPPRESSED)
    total = yes + no
    if yes * 5 >= total * 3:
        return Report(Band.MOSTLY_HELPFUL)
    if no * 5 >= total * 3:
        return Report(Band.MOSTLY_UNHELPFUL)
    return Report(Band.MIXED)


def _lock_client(client: Account) -> None:
    require_role(client, Role.CLIENT)
    if not Account.objects.select_for_update().filter(pk=client.pk, is_active=True).exists():
        raise NotFoundError


def _record(
    edition: LearningPackEdition,
    client: Account,
    number: int,
    version: str,
    helpful: bool,
    *,
    expected_version: str,
) -> None:
    if edition.number != number:
        raise NotFoundError
    if version != expected_version:
        raise OutdatedVersionError
    _, created = LearningPackFeedbackReceipt.objects.get_or_create(
        edition=edition, receipt_index=_receipt(edition, client), defaults={"version": version}
    )
    if created:
        yes, no = counts(edition)
        totals = pack(">QQ", yes + int(helpful), no + int(not helpful))
        edition.feedback_tally_ct = encrypt(settings.MASTER_KEY, _location(edition), totals)
        edition.save(update_fields=["feedback_tally_ct"])


@transaction.atomic
def submit(client: Account, identity: UUID, number: int, version: str, helpful: bool) -> None:
    _lock_client(client)
    edition = _free_edition(client, identity, lock=True)
    _record(edition, client, number, version, helpful, expected_version=VERSION)


@transaction.atomic
def submit_test_purchase(
    client: Account, identity: UUID, number: int, version: str, helpful: bool
) -> None:
    _lock_client(client)
    edition = _test_edition(client, identity, lock=True)
    _record(edition, client, number, version, helpful, expected_version=TEST_PURCHASE_VERSION)
