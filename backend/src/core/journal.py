"""SPEC-0010: client-only encrypted text entries."""

from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import AccessDeniedError, NotFoundError
from core.models import Account, JournalEntry, Purpose, Role
from core.verification import require_role


def _location(entry_id: UUID) -> bytes:
    return aad("core_journalentry", "body", entry_id)


@transaction.atomic
def create(owner: Account, body: str) -> JournalEntry:
    require_role(owner, Role.CLIENT)
    # Account deletion locks this row before it clears the key and deletes the entries.
    current = Account.objects.select_for_update().get(pk=owner.pk)
    if not current.is_active:
        raise AccessDeniedError
    entry = JournalEntry(owner=current)
    entry.body_ct = seal(current, _location(entry.pk), body.encode())
    entry.save(force_insert=True)
    return entry


def list_dates(owner: Account) -> QuerySet[JournalEntry]:
    require_role(owner, Role.CLIENT)
    authorize(owner, owner, Purpose.JOURNAL)
    return JournalEntry.objects.filter(owner=owner).defer("body_ct").order_by("-created_at", "-id")


def read(owner: Account, entry_id: UUID) -> tuple[JournalEntry, str]:
    require_role(owner, Role.CLIENT)
    entry = (
        JournalEntry.objects.select_related("owner")
        .filter(pk=entry_id, owner=owner, owner__is_active=True)
        .first()
    )
    if entry is None:
        raise NotFoundError
    grant = authorize(owner, entry.owner, Purpose.JOURNAL)
    body = unseal(grant, entry.owner, _location(entry.pk), bytes(entry.body_ct)).decode()
    return entry, body


def delete(owner: Account, entry_id: UUID) -> None:
    require_role(owner, Role.CLIENT)
    deleted, _ = JournalEntry.objects.filter(pk=entry_id, owner=owner).delete()
    if not deleted:
        raise NotFoundError


def forget(owner: Account) -> None:
    JournalEntry.objects.filter(owner=owner).delete()
