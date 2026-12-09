"""Private completion of the adult staff guide's fixed learning checks."""

import json
from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum
from typing import Literal, TypedDict
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from core.access import authorize, seal, unseal
from core.calendar_files import private_event
from core.crypto import aad
from core.errors import AccessDeniedError, NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Purpose, Role
from core.planner_dates import at_tehran_time, validate_deadline


class Module(StrEnum):
    COMMUNICATION = "communication"
    PRIVACY = "privacy"
    INCLUSIVE_PLAY = "inclusive-play"


type Answer = Literal["a", "b", "c"]
type Answers = tuple[Answer, Answer]

KEYS: dict[Module, tuple[str, Answers]] = {
    Module.COMMUNICATION: ("communication-1", ("a", "b")),
    Module.PRIVACY: ("privacy-1", ("b", "a")),
    Module.INCLUSIVE_PLAY: ("inclusive-play-1", ("b", "c")),
}
CORE_MODULES = (Module.COMMUNICATION, Module.PRIVACY)


class Saved(TypedDict):
    edition: str
    completed_at: str


@dataclass(frozen=True)
class Completion:
    module: Module
    edition: str
    completed_at: datetime


@dataclass(frozen=True)
class Result:
    score: int
    total: int
    completed_at: datetime | None


@dataclass(frozen=True)
class Record:
    modules: list[Completion]
    completed_at: datetime


def _location(account: Account) -> bytes:
    return aad("core_account", "centre_training", account.pk)


def _current(account: Account, *, lock: bool = False) -> Account:
    roles = (Role.CLIENT, Role.THERAPIST)
    if account.role not in roles:
        raise AccessDeniedError
    rows = Account.objects.filter(pk=account.pk, is_active=True, role__in=roles)
    owner = (rows.select_for_update() if lock else rows).first()
    if owner is None:
        raise NotFoundError
    return owner


def _saved(owner: Account) -> dict[str, Saved]:
    if owner.centre_training_ct is None:
        return {}
    grant = authorize(owner, owner, Purpose.CENTRE_TRAINING)
    raw = unseal(grant, owner, _location(owner), bytes(owner.centre_training_ct))
    rows: dict[str, Saved] = json.loads(raw)
    return rows


def _store(owner: Account, rows: dict[str, Saved]) -> None:
    owner.centre_training_ct = (
        seal(owner, _location(owner), json.dumps(rows).encode()) if rows else None
    )
    owner.save(update_fields=["centre_training_ct"])


def completions(account: Account) -> list[Completion]:
    rows = _saved(_current(account))
    return [
        Completion(module, edition, datetime.fromisoformat(rows[module]["completed_at"]))
        for module, (edition, _) in KEYS.items()
        if module in rows and rows[module]["edition"] == edition
    ]


def completion_record(account: Account) -> Record:
    modules = [item for item in completions(account) if item.module in CORE_MODULES]
    if len(modules) != len(CORE_MODULES):
        raise NotFoundError
    return Record(modules, max(item.completed_at for item in modules))


def refresher(account: Account, day: date, at: time) -> str:
    completion_record(account)
    validate_deadline(day)
    start, now = at_tehran_time(day, at), timezone.now()
    if start <= now:
        raise WrongStateError
    return private_event(
        uid=f"{uuid4()}@reminder.invalid",
        summary="Personal reminder",
        product="Personal Calendar",
        created=now,
        start=start,
        reminder_minutes=0,
    )


@transaction.atomic
def check(account: Account, module: Module, edition: str, answers: Answers) -> Result:
    owner = _current(account, lock=True)
    current, correct = KEYS[module]
    if edition != current:
        raise OutdatedVersionError
    rows = _saved(owner)
    previous = rows.get(module)
    completed = (
        datetime.fromisoformat(previous["completed_at"])
        if previous is not None and previous["edition"] == current
        else None
    )
    score = sum(submitted == expected for submitted, expected in zip(answers, correct, strict=True))
    if score == len(correct) and completed is None:
        completed = timezone.now()
        rows[module] = {"edition": current, "completed_at": completed.isoformat()}
        _store(owner, rows)
    return Result(score, len(correct), completed)


@transaction.atomic
def clear(account: Account, module: Module) -> None:
    owner = _current(account, lock=True)
    rows = _saved(owner)
    if rows.pop(module, None) is not None:
        _store(owner, rows)
