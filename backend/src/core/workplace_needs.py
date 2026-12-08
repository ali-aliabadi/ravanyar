"""Sealed educational topic totals for one workplace programme."""

from dataclasses import dataclass
from enum import StrEnum
from struct import Struct
from typing import Literal

from django.conf import settings

from core.crypto import aad, blind_index, decrypt, encrypt, new_data_key
from core.errors import WrongStateError
from core.models import Account, WorkplaceFeedbackReceipt, WorkplaceProgram
from core.workplace_feedback import MIN_GROUP

VERSION = "workplace-training-topics-1"
COUNTS = Struct(">QQQ")


class Topic(StrEnum):
    COMMUNICATION = "communication"
    WORKLOAD = "workload"
    TEAMWORK = "teamwork"


@dataclass(frozen=True)
class Result:
    result: Literal["suppressed", "tied", "leading"]
    topic: Topic | None = None


def _location(program: WorkplaceProgram, field: str) -> bytes:
    return aad("core_workplaceprogram", field, program.pk)


def _receipt(program: WorkplaceProgram, client: Account) -> str:
    return blind_index(f"workplace-needs-receipt:{program.pk}:{client.pk}")


def _key(program: WorkplaceProgram) -> bytes:
    if program.needs_key_ct is None:
        raise WrongStateError
    return decrypt(
        settings.MASTER_KEY, _location(program, "needs_key"), bytes(program.needs_key_ct)
    )


def _tally(program: WorkplaceProgram, key: bytes) -> dict[Topic, int]:
    if program.needs_tally_ct is None:
        raise WrongStateError
    totals = COUNTS.unpack(
        decrypt(key, _location(program, "needs_tally"), bytes(program.needs_tally_ct))
    )
    return {topic: int(total) for topic, total in zip(Topic, totals, strict=True)}


def tally(program: WorkplaceProgram) -> dict[Topic, int]:
    return _tally(program, _key(program))


def result(program: WorkplaceProgram) -> Result:
    totals = tally(program)
    if min(totals.values()) < MIN_GROUP:
        return Result("suppressed")
    biggest = max(totals.values())
    leaders = [topic for topic, count in totals.items() if count == biggest]
    return Result("leading", leaders[0]) if len(leaders) == 1 else Result("tied")


def prepare(program: WorkplaceProgram) -> None:
    key = new_data_key()
    program.needs_key_ct = encrypt(settings.MASTER_KEY, _location(program, "needs_key"), key)
    program.needs_tally_ct = encrypt(key, _location(program, "needs_tally"), COUNTS.pack(0, 0, 0))
    program.needs_version = VERSION
    program.save(update_fields=["needs_key_ct", "needs_tally_ct", "needs_version"])


def submitted(program: WorkplaceProgram, client: Account) -> bool:
    return WorkplaceFeedbackReceipt.objects.filter(
        program=program, receipt_index=_receipt(program, client)
    ).exists()


def record(program: WorkplaceProgram, client: Account, topic: Topic) -> None:
    """Record the first choice under the caller's program row lock."""
    key = _key(program)
    _, created = WorkplaceFeedbackReceipt.objects.get_or_create(
        program=program, receipt_index=_receipt(program, client)
    )
    if not created:
        return
    totals = _tally(program, key)
    totals[topic] += 1
    program.needs_tally_ct = encrypt(
        key, _location(program, "needs_tally"), COUNTS.pack(*(totals[choice] for choice in Topic))
    )
    program.save(update_fields=["needs_tally_ct"])
