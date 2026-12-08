"""Invited access to educational workplace program information, without enrollment."""

from dataclasses import dataclass
from datetime import datetime
from secrets import token_urlsafe
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.calendar_files import CalendarSlot, private_schedule
from core.crypto import blind_index
from core.errors import BadTimeError, NotFoundError, WrongStateError
from core.models import Account, Role, WorkplaceActivity, WorkplaceProgram
from core.verification import require_role


@dataclass(frozen=True)
class IssuedInvite:
    id: UUID
    code: str


@dataclass(frozen=True)
class OpenProgram:
    title: str
    overview: str
    schedule: list[WorkplaceActivity]


def _index(code: str) -> str:
    return blind_index(f"workplace-program-invite:{code}")


def issue(admin: Account, title: str, overview: str) -> IssuedInvite:
    require_role(admin, Role.ADMIN)
    code = token_urlsafe(24)
    program = WorkplaceProgram.objects.create(
        title=title, overview=overview, invite_index=_index(code)
    )
    return IssuedInvite(program.pk, code)


def list_programs(admin: Account) -> QuerySet[WorkplaceProgram]:
    require_role(admin, Role.ADMIN)
    return WorkplaceProgram.objects.defer("invite_index").order_by("-created_at", "-id")


def retire(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    if not WorkplaceProgram.objects.filter(pk=identity).update(
        retired_at=Coalesce("retired_at", timezone.now())
    ):
        raise NotFoundError


def open_program(client: Account, code: str) -> OpenProgram:
    require_role(client, Role.CLIENT)
    program = (
        WorkplaceProgram.objects.filter(invite_index=_index(code), retired_at__isnull=True)
        .only("title", "overview")
        .first()
    )
    if program is None:
        raise NotFoundError
    return OpenProgram(program.title, program.overview, list(_future(program.pk)))


def _future(program_id: UUID) -> QuerySet[WorkplaceActivity]:
    return WorkplaceActivity.objects.filter(
        program_id=program_id, end_at__gt=timezone.now()
    ).order_by("start_at", "id")


def calendar(client: Account, code: str) -> str:
    program = open_program(client, code)
    now = timezone.now()
    slots = [
        CalendarSlot(
            f"{blind_index(f'workplace-calendar:{client.pk}:{activity.pk}')[:32]}@program.invalid",
            activity.start_at,
            activity.end_at,
        )
        for activity in program.schedule
        if activity.start_at > now
    ]
    if not slots:
        raise WrongStateError
    return private_schedule(
        product="Program Calendar",
        summary="Scheduled activity",
        created=now,
        slots=slots,
        reminder_minutes=30,
    )


def schedule(admin: Account, identity: UUID) -> QuerySet[WorkplaceActivity]:
    require_role(admin, Role.ADMIN)
    if not WorkplaceProgram.objects.filter(pk=identity).exists():
        raise NotFoundError
    return _future(identity)


def _editable(admin: Account, identity: UUID) -> WorkplaceProgram:
    require_role(admin, Role.ADMIN)
    program = WorkplaceProgram.objects.select_for_update().filter(pk=identity).first()
    if program is None:
        raise NotFoundError
    if program.retired_at is not None:
        raise WrongStateError
    return program


@transaction.atomic
def add_activity(
    admin: Account, identity: UUID, title: str, start_at: datetime, end_at: datetime
) -> UUID:
    program = _editable(admin, identity)
    if start_at <= timezone.now() or end_at <= start_at:
        raise BadTimeError
    return WorkplaceActivity.objects.create(
        program=program, title=title, start_at=start_at, end_at=end_at
    ).pk


@transaction.atomic
def remove_activity(admin: Account, identity: UUID, activity_id: UUID) -> None:
    program = _editable(admin, identity)
    removed, _ = WorkplaceActivity.objects.filter(pk=activity_id, program=program).delete()
    if not removed:
        raise NotFoundError
