"""A specialist-authored response for the client who expressly requested it."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import referrals
from core.access import (
    OPINION_SHARE_VERSION,
    SECOND_OPINION_VERSIONS,
    WRITTEN_OPINION_VERSION,
    active_opinion_shares,
    active_referrals,
    authorize,
    seal,
    unseal,
)
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Purpose, Referral, ReferralStatus, Review, Role
from core.verification import require_role


@dataclass(frozen=True)
class State:
    consent_version: str
    permitted: bool
    can_publish: bool
    published_at: datetime | None
    text: str | None
    share_version: str | None
    shared: bool


def _accepted(rows: QuerySet[Referral], identity: UUID) -> QuerySet[Referral]:
    return rows.filter(
        pk=identity,
        status=ReferralStatus.SHARED,
        version__in=SECOND_OPINION_VERSIONS,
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
    item = _accepted(rows, identity).select_related("booking__client").first()
    forwarded = False
    if item is None and not client:
        item = (
            active_opinion_shares(actor)
            .filter(pk=identity)
            .select_related("booking__client")
            .first()
        )
        forwarded = item is not None
    if item is None:
        raise NotFoundError
    allowed = _permitted(item)
    text = None
    if (client or forwarded) and allowed and item.opinion_ct is not None:
        owner = item.booking.client
        grant = authorize(actor, owner, Purpose.WRITTEN_OPINION, resource=item.pk)
        text = unseal(grant, owner, _location(item), bytes(item.opinion_ct)).decode()
    return State(
        WRITTEN_OPINION_VERSION,
        allowed,
        not client and not forwarded and allowed and item.opinion_ct is None,
        item.opinion_published_at,
        text,
        OPINION_SHARE_VERSION if client and text is not None else None,
        client
        and item.opinion_shared_at is not None
        and item.opinion_share_version == OPINION_SHARE_VERSION,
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
        opinion_shared_at=None,
        opinion_share_version="",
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


@transaction.atomic
def share(client: Account, identity: UUID, version: str) -> None:
    item = referrals.lock_for_client(client, identity)
    if version != OPINION_SHARE_VERSION:
        raise OutdatedVersionError
    if (
        not _permitted(item)
        or item.opinion_ct is None
        or not _accepted(
            Referral.objects.filter(
                booking__slot__therapist__is_active=True,
                booking__slot__therapist__therapist_profile__status=Review.APPROVED,
            ),
            item.pk,
        ).exists()
    ):
        raise WrongStateError
    if item.opinion_shared_at is None or item.opinion_share_version != version:
        item.opinion_shared_at = timezone.now()
        item.opinion_share_version = version
        item.save(update_fields=["opinion_shared_at", "opinion_share_version"])


@transaction.atomic
def stop_sharing(client: Account, identity: UUID) -> None:
    item = referrals.lock_for_client(client, identity)
    Referral.objects.filter(pk=item.pk).update(opinion_shared_at=None, opinion_share_version="")
