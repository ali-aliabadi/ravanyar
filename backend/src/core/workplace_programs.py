"""Invited access to educational workplace program information, without enrollment."""

from dataclasses import dataclass
from secrets import token_urlsafe
from uuid import UUID

from django.db.models import QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.crypto import blind_index
from core.errors import NotFoundError
from core.models import Account, Role, WorkplaceProgram
from core.verification import require_role


@dataclass(frozen=True)
class IssuedInvite:
    id: UUID
    code: str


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


def open_program(client: Account, code: str) -> WorkplaceProgram:
    require_role(client, Role.CLIENT)
    program = (
        WorkplaceProgram.objects.filter(invite_index=_index(code), retired_at__isnull=True)
        .only("title", "overview")
        .first()
    )
    if program is None:
        raise NotFoundError
    return program
