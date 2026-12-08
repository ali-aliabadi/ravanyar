"""A program-scoped encrypted tally without individual answer records."""

from enum import StrEnum
from struct import pack, unpack

from django.conf import settings

from core.crypto import aad, blind_index, decrypt, encrypt, new_data_key
from core.errors import WrongStateError
from core.models import Account, WorkplaceFeedbackReceipt, WorkplaceProgram

VERSION = "workplace-usefulness-draft-1"
MIN_GROUP = 5


class Band(StrEnum):
    SUPPRESSED = "suppressed"
    MOSTLY_HELPFUL = "mostly_helpful"
    MIXED = "mixed"
    MOSTLY_UNHELPFUL = "mostly_unhelpful"


def _location(program: WorkplaceProgram, field: str) -> bytes:
    return aad("core_workplaceprogram", field, program.pk)


def _receipt(program: WorkplaceProgram, client: Account) -> str:
    return blind_index(f"workplace-feedback-receipt:{program.pk}:{client.pk}")


def _key(program: WorkplaceProgram) -> bytes:
    if program.feedback_key_ct is None:
        raise WrongStateError
    return decrypt(
        settings.MASTER_KEY, _location(program, "feedback_key"), bytes(program.feedback_key_ct)
    )


def _counts(program: WorkplaceProgram, key: bytes) -> tuple[int, int]:
    if program.feedback_tally_ct is None:
        raise WrongStateError
    yes, no = unpack(
        ">QQ", decrypt(key, _location(program, "feedback_tally"), bytes(program.feedback_tally_ct))
    )
    return int(yes), int(no)


def tally(program: WorkplaceProgram) -> tuple[int, int]:
    return _counts(program, _key(program))


def band(program: WorkplaceProgram) -> Band:
    yes, no = tally(program)
    if min(yes, no) < MIN_GROUP:
        return Band.SUPPRESSED
    total = yes + no
    if yes * 5 >= total * 3:
        return Band.MOSTLY_HELPFUL
    if no * 5 >= total * 3:
        return Band.MOSTLY_UNHELPFUL
    return Band.MIXED


def prepare(program: WorkplaceProgram) -> None:
    key = new_data_key()
    program.feedback_key_ct = encrypt(settings.MASTER_KEY, _location(program, "feedback_key"), key)
    program.feedback_tally_ct = encrypt(
        key, _location(program, "feedback_tally"), pack(">QQ", 0, 0)
    )
    program.feedback_version = VERSION
    program.save(update_fields=["feedback_key_ct", "feedback_tally_ct", "feedback_version"])


def submitted(program: WorkplaceProgram, client: Account) -> bool:
    return WorkplaceFeedbackReceipt.objects.filter(
        program=program, receipt_index=_receipt(program, client)
    ).exists()


def record(program: WorkplaceProgram, client: Account, helpful: bool) -> None:
    """Update both records within the caller's transaction and program lock."""
    key = _key(program)
    _, created = WorkplaceFeedbackReceipt.objects.get_or_create(
        program=program, receipt_index=_receipt(program, client)
    )
    if not created:
        return
    yes, no = _counts(program, key)
    program.feedback_tally_ct = encrypt(
        key,
        _location(program, "feedback_tally"),
        pack(">QQ", yes + int(helpful), no + int(not helpful)),
    )
    program.save(update_fields=["feedback_tally_ct"])
