"""Optional consent for a snapshot of a client's self-reported goals."""

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core import record_profile, referrals
from core.access import active_referrals, authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Purpose, Referral, Role
from core.verification import require_role

VERSION = "referral-client-goals-1"


@dataclass(frozen=True)
class State:
    shared: str | None = None
    shared_at: datetime | None = None
    preview: str | None = None
    revision: str | None = None
    version: str | None = None


def _location(identity: UUID) -> bytes:
    return aad("core_referral", "client_goals", identity)


def _snapshot(actor: Account, owner: Account, item: Referral) -> str | None:
    if item.goals_snapshot_ct is None or item.goals_share_version != VERSION:
        return None
    grant = authorize(actor, owner, Purpose.REFERRAL, resource=item.pk)
    return unseal(grant, owner, _location(item.pk), bytes(item.goals_snapshot_ct)).decode()


def _preview(owner: Account) -> tuple[str | None, str | None]:
    goals = record_profile.read(owner).goals
    if not goals or owner.record_profile_ct is None:
        return None, None
    return goals, sha256(bytes(owner.record_profile_ct)).hexdigest()


def _check_active(item: Referral) -> None:
    if not active_referrals(item.recipient).filter(pk=item.pk).exists():
        raise WrongStateError


@transaction.atomic
def read(actor: Account, identity: UUID) -> State:
    if actor.role == Role.CLIENT:
        item = (
            Referral.objects.select_for_update(of=("self",))
            .select_related("recipient")
            .filter(pk=identity, booking__client=actor, booking__client__is_active=True)
            .first()
        )
        if item is None:
            raise NotFoundError
        _check_active(item)
        goals, revision = _preview(actor)
        shared = _snapshot(actor, actor, item)
        return State(shared, item.goals_shared_at, goals, revision, VERSION)

    require_role(actor, Role.THERAPIST)
    item = (
        active_referrals(actor)
        .select_for_update(of=("self",))
        .select_related("booking__client")
        .filter(pk=identity)
        .first()
    )
    if item is None:
        raise NotFoundError
    shared = _snapshot(actor, item.booking.client, item)
    return State(shared, item.goals_shared_at)


@transaction.atomic
def share(client: Account, identity: UUID, version: str, revision: str) -> None:
    require_role(client, Role.CLIENT)
    owner = (
        Account.objects.select_for_update(no_key=True).filter(pk=client.pk, is_active=True).first()
    )
    if owner is None:
        raise NotFoundError
    item = referrals.lock_for_client(owner, identity)
    _check_active(item)
    preview, current_revision = _preview(owner)
    if version != VERSION or revision != current_revision:
        raise OutdatedVersionError
    if preview is None:
        raise WrongStateError
    if _snapshot(owner, owner, item) == preview:
        return
    item.goals_snapshot_ct = seal(owner, _location(item.pk), preview.encode())
    item.goals_shared_at = timezone.now()
    item.goals_share_version = VERSION
    item.save(update_fields=["goals_snapshot_ct", "goals_shared_at", "goals_share_version"])


@transaction.atomic
def withdraw(client: Account, identity: UUID) -> None:
    item = referrals.lock_for_client(client, identity)
    item.goals_snapshot_ct = None
    item.goals_shared_at = None
    item.goals_share_version = ""
    item.save(update_fields=["goals_snapshot_ct", "goals_shared_at", "goals_share_version"])
