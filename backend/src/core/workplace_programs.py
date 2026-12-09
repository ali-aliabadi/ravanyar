"""Invited access to educational workplace program information, without enrollment."""

from dataclasses import dataclass
from datetime import date, datetime
from secrets import token_urlsafe
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core import workplace_feedback, workplace_needs
from core.calendar_files import CalendarSlot, private_schedule
from core.crypto import blind_index
from core.errors import (
    BadDeadlineError,
    BadTimeError,
    NotFoundError,
    OutdatedVersionError,
    WrongStateError,
)
from core.models import Account, Role, WorkplaceActivity, WorkplaceFeedbackReceipt, WorkplaceProgram
from core.planner_dates import tehran_today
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
    offers_private_consultation: bool = False
    feedback_version: str | None = None
    feedback_submitted: bool | None = None
    needs_version: str | None = None
    needs_submitted: bool | None = None
    invite_ends_on: date | None = None


def _index(code: str) -> str:
    return blind_index(f"workplace-program-invite:{code}")


def _expired(ends_on: date | None) -> bool:
    return ends_on is not None and ends_on < tehran_today()


@transaction.atomic
def issue(
    admin: Account,
    title: str,
    overview: str,
    *,
    collect_feedback: bool = False,
    collect_needs: bool = False,
    offers_private_consultation: bool = False,
    invite_ends_on: date | None = None,
) -> IssuedInvite:
    require_role(admin, Role.ADMIN)
    if _expired(invite_ends_on):
        raise BadDeadlineError
    code = token_urlsafe(24)
    program = WorkplaceProgram.objects.create(
        title=title,
        overview=overview,
        invite_index=_index(code),
        invite_ends_on=invite_ends_on,
        offers_private_consultation=offers_private_consultation,
    )
    if collect_feedback:
        workplace_feedback.prepare(program)
    if collect_needs:
        workplace_needs.prepare(program)
    return IssuedInvite(program.pk, code)


def list_programs(admin: Account) -> QuerySet[WorkplaceProgram]:
    require_role(admin, Role.ADMIN)
    return WorkplaceProgram.objects.defer(
        "invite_index", "feedback_key_ct", "feedback_tally_ct", "needs_key_ct", "needs_tally_ct"
    ).order_by("-created_at", "-id")


@transaction.atomic
def retire(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    if not WorkplaceProgram.objects.filter(pk=identity).update(
        retired_at=Coalesce("retired_at", timezone.now())
    ):
        raise NotFoundError
    WorkplaceFeedbackReceipt.objects.filter(program_id=identity).delete()


def _invited(client: Account, code: str, *, lock: bool = False) -> WorkplaceProgram:
    require_role(client, Role.CLIENT)
    rows = WorkplaceProgram.objects.filter(invite_index=_index(code), retired_at__isnull=True)
    if lock:
        rows = rows.select_for_update()
    else:
        rows = rows.only(
            "title",
            "overview",
            "invite_ends_on",
            "feedback_version",
            "needs_version",
            "offers_private_consultation",
        )
    program = rows.first()
    if program is None or _expired(program.invite_ends_on):
        raise NotFoundError
    return program


def open_program(client: Account, code: str) -> OpenProgram:
    program = _invited(client, code)
    schedule = list(_future(program.pk))
    feedback = program.feedback_version == workplace_feedback.VERSION
    needs = program.needs_version == workplace_needs.VERSION
    return OpenProgram(
        program.title,
        program.overview,
        schedule,
        offers_private_consultation=program.offers_private_consultation,
        feedback_version=program.feedback_version if feedback else None,
        feedback_submitted=workplace_feedback.submitted(program, client) if feedback else None,
        needs_version=program.needs_version if needs else None,
        needs_submitted=workplace_needs.submitted(program, client) if needs else None,
        invite_ends_on=program.invite_ends_on,
    )


@transaction.atomic
def record_feedback(client: Account, code: str, version: str, helpful: bool) -> None:
    program = _invited(client, code, lock=True)
    if not program.feedback_version:
        raise WrongStateError
    if version != workplace_feedback.VERSION or version != program.feedback_version:
        raise OutdatedVersionError
    workplace_feedback.record(program, client, helpful)


def feedback_report(admin: Account, identity: UUID) -> workplace_feedback.Band:
    require_role(admin, Role.ADMIN)
    program = WorkplaceProgram.objects.filter(pk=identity, feedback_key_ct__isnull=False).first()
    if program is None:
        raise NotFoundError
    if program.retired_at is None:
        raise WrongStateError
    return workplace_feedback.band(program)


@transaction.atomic
def record_need(client: Account, code: str, version: str, topic: workplace_needs.Topic) -> None:
    program = _invited(client, code, lock=True)
    if not program.needs_version:
        raise WrongStateError
    if version != workplace_needs.VERSION or version != program.needs_version:
        raise OutdatedVersionError
    workplace_needs.record(program, client, topic)


def needs_report(admin: Account, identity: UUID) -> workplace_needs.Result:
    require_role(admin, Role.ADMIN)
    program = WorkplaceProgram.objects.filter(
        pk=identity, needs_version=workplace_needs.VERSION
    ).first()
    if program is None:
        raise NotFoundError
    if program.retired_at is None:
        raise WrongStateError
    return workplace_needs.result(program)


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
    if program.retired_at is not None or _expired(program.invite_ends_on):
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
