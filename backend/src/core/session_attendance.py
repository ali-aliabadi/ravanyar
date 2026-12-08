"""A treating therapist's confirmed result for a closed appointment."""

from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core import booking
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Booking, BookingStatus, Purpose, Review, Role, SessionAttendance
from core.verification import require_role


class Result(StrEnum):
    HELD = "held"
    DID_NOT_TAKE_PLACE = "did_not_take_place"
    INTERRUPTED = "interrupted"


def _location(identity: UUID) -> bytes:
    return aad("core_sessionattendance", "result", identity)


def _closed(actor: Account, identity: UUID) -> Booking:
    session, _ = booking.participant(actor, identity)
    if not session.client.is_active:
        raise NotFoundError
    if (
        actor.role == Role.THERAPIST
        and not Account.objects.filter(
            pk=actor.pk, is_active=True, therapist_profile__status=Review.APPROVED
        ).exists()
    ):
        raise NotFoundError
    if (
        session.status != BookingStatus.BOOKED
        or session.slot.start_at + booking.CLOSES > timezone.now()
    ):
        raise WrongStateError
    return session


def read(actor: Account, identity: UUID) -> Result | None:
    session = _closed(actor, identity)
    row = SessionAttendance.objects.filter(pk=identity).first()
    if row is None:
        return None
    owner = session.client
    grant = authorize(actor, owner, Purpose.SESSION_ATTENDANCE, resource=identity)
    return Result(unseal(grant, owner, _location(identity), bytes(row.result_ct)).decode())


@transaction.atomic
def save(therapist: Account, identity: UUID, result: Result | None) -> None:
    require_role(therapist, Role.THERAPIST)
    session, _ = booking.participant(therapist, identity)
    accounts = {
        account.pk: account
        for account in Account.objects.select_for_update()
        .filter(pk__in=[therapist.pk, session.client_id], is_active=True)
        .order_by("pk")
    }
    if len(accounts) != 2:
        raise NotFoundError
    session = _closed(therapist, identity)
    if result is None:
        SessionAttendance.objects.filter(pk=identity).delete()
        return
    encrypted = seal(accounts[session.client_id], _location(identity), result.value.encode())
    SessionAttendance.objects.update_or_create(booking=session, defaults={"result_ct": encrypted})


def forget(account: Account) -> None:
    SessionAttendance.objects.filter(
        Q(booking__client=account) | Q(booking__slot__therapist=account)
    ).delete()
