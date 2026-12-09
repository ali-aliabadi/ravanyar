"""SPEC-0016: optional AI consent must cover both this use and this exact booking."""

from dataclasses import dataclass
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from core import gemini
from core.booking import CLOSES, participant
from core.crypto import blind_index
from core.errors import AccessDeniedError, OutdatedVersionError, WrongStateError
from core.models import (
    Account,
    Booking,
    BookingStatus,
    Consent,
    Document,
    NoteStatus,
    SessionAiConsent,
    SessionNote,
)


@dataclass(frozen=True)
class State:
    version: str
    active: bool
    can_enable: bool


def current_version() -> str:
    version: str = settings.OPTIONAL_CONSENTS[Document.SESSION_AI]
    return version


def account_enabled(account: Account) -> bool:
    return Consent.objects.filter(
        account=account, document=Document.SESSION_AI, version=current_version(), withdrawn_at=None
    ).exists()


def allowlisted_pair(booking: Booking) -> bool:
    test_indexes = {blind_index(phone) for phone in settings.TEST_PHONES}
    return {booking.client.phone_index, booking.slot.therapist.phone_index} <= test_indexes


def synthetic_booking(booking: Booking) -> bool:
    return gemini.enabled() and allowlisted_pair(booking)


def both_enabled(booking: Booking) -> bool:
    parties = [booking.client, booking.slot.therapist]
    ids = [account.pk for account in parties]
    return all(account.is_active and account_enabled(account) for account in parties) and (
        SessionAiConsent.objects.filter(
            booking=booking, account_id__in=ids, version=current_version(), withdrawn_at=None
        ).count()
        == len(ids)
    )


def _state(booking: Booking, account: Account) -> State:
    own = SessionAiConsent.objects.filter(booking=booking, account=account)
    version = current_version()
    eligible = (
        booking.status == BookingStatus.BOOKED
        and timezone.now() < booking.slot.start_at + CLOSES
        and account_enabled(account)
    )
    return State(
        version=version,
        active=eligible and own.filter(version=version, withdrawn_at=None).exists(),
        can_enable=eligible
        and synthetic_booking(booking)
        and not own.filter(withdrawn_at__isnull=False).exists(),
    )


def state(account: Account, booking_id: UUID) -> State:
    booking, _ = participant(account, booking_id)
    return _state(booking, account)


def history(account: Account, booking_id: UUID) -> QuerySet[SessionAiConsent]:
    booking, _ = participant(account, booking_id)
    return (
        SessionAiConsent.objects.filter(booking=booking, account=account)
        .only("version", "given_at", "withdrawn_at")
        .order_by("-given_at", "-pk")
    )


@transaction.atomic
def update(account: Account, booking_id: UUID, enabled: bool, version: str | None) -> State:
    account = Account.objects.select_for_update().get(pk=account.pk)
    if not account.is_active:
        raise AccessDeniedError
    booking, _ = participant(account, booking_id)
    if enabled:
        current = _state(booking, account)
        if version != current.version:
            raise OutdatedVersionError
        if not current.can_enable:
            raise WrongStateError
        SessionAiConsent.objects.get_or_create(booking=booking, account=account, version=version)
    else:
        removed = SessionAiConsent.objects.filter(
            booking=booking, account=account, withdrawn_at=None
        ).update(withdrawn_at=timezone.now())
        if removed:
            SessionNote.objects.filter(
                booking=booking, status__in=[NoteStatus.LISTENING, NoteStatus.DRAFTED]
            ).delete()
    return _state(booking, account)


def withdraw_for_account(account: Account) -> None:
    SessionAiConsent.objects.filter(account=account, withdrawn_at=None).update(
        withdrawn_at=timezone.now()
    )


def forget(account: Account) -> None:
    linked = Q(booking__client=account) | Q(booking__slot__therapist=account)
    SessionAiConsent.objects.filter(linked).delete()
