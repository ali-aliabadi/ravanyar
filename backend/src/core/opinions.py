"""A specialist-authored response for the client who expressly requested it."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import referrals
from core.access import SECOND_OPINION_VERSION, active_referrals, authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Purpose, Referral, ReferralStatus, Role
from core.verification import require_role

WRITTEN_OPINION_VERSION = "written-opinion-draft-1"


@dataclass(frozen=True)
class State:
    consent_version: str
    permitted: bool
    can_publish: bool
    published_at: datetime | None
    text: str | None


def _accepted(rows: QuerySet[Referral], identity: UUID) -> QuerySet[Referral]:
    return rows.filter(
        pk=identity,
        status=ReferralStatus.SHARED,
        version=SECOND_OPINION_VERSION,
        accepted_at__isnull=False,
        expires_at__gt=timezone.now(),
        question_ct__isnull=False,
    )


def _location(item: Referral) -> bytes:
    return aad("core_referral", "written_opinion", item.pk)


def _permitted(item: Referral) -> bool:
    return (
        item.opinion_consent_at is not None
        and item.opinion_consent_version == WRITTEN_OPINION_VERSION
    )


def state(actor: Account, identity: UUID) -> State:
    client = actor.role == Role.CLIENT
    rows = (
        Referral.objects.filter(booking__client=actor, booking__client__is_active=True)
        if client
        else active_referrals(actor)
    )
    item = _accepted(rows, identity).first()
    if item is None:
        raise NotFoundError
    allowed = _permitted(item)
    text = None
    if client and allowed and item.opinion_ct is not None:
        grant = authorize(actor, actor, Purpose.WRITTEN_OPINION, resource=item.pk)
        text = unseal(grant, actor, _location(item), bytes(item.opinion_ct)).decode()
    return State(
        WRITTEN_OPINION_VERSION,
        allowed,
        not client and allowed and item.opinion_ct is None,
        item.opinion_published_at,
        text,
    )


@transaction.atomic
def allow(client: Account, identity: UUID, version: str) -> None:
    item = referrals.lock_for_client(client, identity)
    if version != WRITTEN_OPINION_VERSION:
        raise OutdatedVersionError
    if not _accepted(Referral.objects.all(), item.pk).exists():
        raise NotFoundError
    if not _permitted(item):
        item.opinion_consent_at = timezone.now()
        item.opinion_consent_version = version
        item.save(update_fields=["opinion_consent_at", "opinion_consent_version"])


@transaction.atomic
def revoke(client: Account, identity: UUID) -> None:
    item = referrals.lock_for_client(client, identity)
    Referral.objects.filter(pk=item.pk).update(
        opinion_ct=None,
        opinion_published_at=None,
        opinion_consent_at=None,
        opinion_consent_version="",
    )


@transaction.atomic
def publish(recipient: Account, identity: UUID, text: str) -> None:
    require_role(recipient, Role.THERAPIST)
    item = (
        _accepted(active_referrals(recipient), identity)
        .select_for_update(of=("self",))
        .select_related("booking__client")
        .first()
    )
    now = timezone.now()
    if item is None or item.expires_at <= now:
        raise NotFoundError
    if not _permitted(item) or item.opinion_ct is not None:
        raise WrongStateError
    item.opinion_ct = seal(item.booking.client, _location(item), text.encode())
    item.opinion_published_at = now
    item.save(update_fields=["opinion_ct", "opinion_published_at"])
