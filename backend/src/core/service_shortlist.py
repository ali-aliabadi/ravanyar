"""Owner-held shortlist for professional directory listings."""

import json
from typing import Literal, NotRequired, TypedDict
from uuid import UUID

from django.db import transaction

from core import marketplace
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import AccessDeniedError, NotFoundError, WrongStateError
from core.models import Account, CatalogProduct, Purpose, Role

MAX_LISTINGS = 20
type Progress = Literal["saved", "contacted", "completed"]


class FollowUpPlan(TypedDict):
    quoted_rial: int | None
    follow_up_on: str | None


class FollowUp(TypedDict):
    revision: str
    status: Progress
    plan: NotRequired[FollowUpPlan]


type Saved = dict[str, str | FollowUp]


class Entry(TypedDict):
    id: UUID
    listing: CatalogProduct | None
    status: Progress
    plan: NotRequired[FollowUpPlan]


def _owner(actor: Account, *, lock: bool = False) -> Account:
    roles = (Role.CLIENT, Role.THERAPIST)
    if actor.role not in roles:
        raise AccessDeniedError
    rows = Account.objects.filter(pk=actor.pk, is_active=True, role__in=roles)
    owner = (rows.select_for_update() if lock else rows).first()
    if owner is None:
        raise NotFoundError
    return owner


def _location(owner: Account) -> bytes:
    return aad("core_account", "service_shortlist", owner.pk)


def _saved(owner: Account) -> Saved:
    if owner.service_shortlist_ct is None:
        return {}
    grant = authorize(owner, owner, Purpose.SERVICE_SHORTLIST)
    raw = unseal(grant, owner, _location(owner), bytes(owner.service_shortlist_ct))
    values: Saved = json.loads(raw)
    return values


def _store(owner: Account, saved: Saved) -> None:
    owner.service_shortlist_ct = (
        seal(owner, _location(owner), json.dumps(saved).encode()) if saved else None
    )
    owner.save(update_fields=["service_shortlist_ct"])


def entries(actor: Account) -> list[Entry]:
    saved = _saved(_owner(actor))
    listings = marketplace.browse(None, services=True).in_bulk(saved)
    entries = []
    for key, value in saved.items():
        follow_up = _follow_up(value)
        identity = UUID(key)
        listing = listings.get(identity)
        if listing is not None and marketplace.review_revision(listing) != follow_up["revision"]:
            listing = None
        entry = Entry(id=identity, listing=listing, status=follow_up["status"])
        if listing is not None and "plan" in follow_up:
            entry["plan"] = follow_up["plan"]
        entries.append(entry)
    return entries


def _follow_up(value: str | FollowUp) -> FollowUp:
    return {"revision": value, "status": "saved"} if isinstance(value, str) else value


def _require_current_listing(identity: UUID, revision: str) -> None:
    listing = (
        marketplace.browse(None, services=True).select_for_update().filter(pk=identity).first()
    )
    if listing is None:
        raise NotFoundError
    if marketplace.review_revision(listing) != revision:
        raise WrongStateError


@transaction.atomic
def save(actor: Account, identity: UUID, revision: str) -> None:
    owner = _owner(actor, lock=True)
    _require_current_listing(identity, revision)
    saved = _saved(owner)
    key = str(identity)
    previous = saved.get(key)
    if previous is not None and _follow_up(previous)["revision"] == revision:
        return
    if previous is None and len(saved) >= MAX_LISTINGS:
        raise WrongStateError
    saved[key] = revision
    _store(owner, saved)


@transaction.atomic
def change_status(
    actor: Account,
    identity: UUID,
    revision: str,
    status: Progress,
    plan: FollowUpPlan | None,
) -> None:
    owner = _owner(actor, lock=True)
    saved = _saved(owner)
    key = str(identity)
    previous = saved.get(key)
    if previous is None:
        raise NotFoundError
    follow_up = _follow_up(previous)
    if follow_up["revision"] != revision:
        raise WrongStateError
    _require_current_listing(identity, revision)
    updated = follow_up.copy()
    updated["status"] = status
    if plan is not None:
        if plan["quoted_rial"] is None and plan["follow_up_on"] is None:
            updated.pop("plan", None)
        else:
            updated["plan"] = plan
    if updated != follow_up:
        saved[key] = revision if status == "saved" and "plan" not in updated else updated
        _store(owner, saved)


@transaction.atomic
def remove(actor: Account, identity: UUID) -> None:
    owner = _owner(actor, lock=True)
    saved = _saved(owner)
    if saved.pop(str(identity), None) is not None:
        _store(owner, saved)
