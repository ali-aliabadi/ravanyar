"""Single-use owner consent for transcribing a synthetic voice journal entry."""

from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import gemini, journal
from core.crypto import blind_index
from core.errors import (
    AccessDeniedError,
    NotFoundError,
    OutdatedVersionError,
    TranscriptionUnavailableError,
    WrongStateError,
)
from core.models import Account, JournalEntry, JournalTranscriptionConsent, Role
from core.services import has_current_consent
from core.verification import require_role

VERSION = "journal-transcription-1"
GRANT_TTL = timedelta(minutes=5)


def available(owner: Account) -> bool:
    return (
        gemini.enabled()
        and bool(settings.VOICE_JOURNAL_UPLOADS)
        and owner.role == Role.CLIENT
        and owner.is_active
        and any(owner.phone_index == blind_index(phone) for phone in settings.TEST_PHONES)
    )


@transaction.atomic
def grant(owner: Account, entry_id: UUID, version: str) -> UUID:
    if not available(owner):
        raise AccessDeniedError
    if version != VERSION:
        raise OutdatedVersionError
    entry = (
        JournalEntry.objects.select_for_update(of=("self",))
        .filter(pk=entry_id, owner=owner, owner__is_active=True, audio_format__isnull=False)
        .only("id")
        .first()
    )
    if entry is None:
        raise NotFoundError
    return JournalTranscriptionConsent.objects.create(entry=entry, version=version).id


def _owned(
    owner: Account, entry_id: UUID, receipt_id: UUID
) -> QuerySet[JournalTranscriptionConsent]:
    require_role(owner, Role.CLIENT)
    return JournalTranscriptionConsent.objects.filter(
        pk=receipt_id, entry_id=entry_id, entry__owner=owner, entry__owner__is_active=True
    )


def withdraw(owner: Account, entry_id: UUID, receipt_id: UUID) -> None:
    receipt = _owned(owner, entry_id, receipt_id)
    if not receipt.exists():
        raise NotFoundError
    receipt.filter(withdrawn_at=None).update(withdrawn_at=timezone.now())


def draft(owner: Account, entry_id: UUID, receipt_id: UUID) -> str:
    if not available(owner):
        raise AccessDeniedError
    receipt = _owned(owner, entry_id, receipt_id)
    if not receipt.exists():
        raise NotFoundError
    active = receipt.filter(version=VERSION, withdrawn_at=None)
    now = timezone.now()
    if not active.filter(used_at=None, given_at__gte=now - GRANT_TTL).update(used_at=now):
        raise WrongStateError
    media, clip = journal.read_audio(owner, entry_id)
    if not active.exists() or not has_current_consent(owner):
        raise WrongStateError
    try:
        text = gemini.transcribe_journal(media, clip)
    except gemini.GeminiError:
        raise TranscriptionUnavailableError from None
    if not active.exists() or not has_current_consent(owner):
        raise WrongStateError
    return text[:4000]
