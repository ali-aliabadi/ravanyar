"""Owner-held shortlist for professional directory listings."""

import json
from dataclasses import dataclass
from uuid import UUID

from django.db import transaction

from core import marketplace
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import AccessDeniedError, NotFoundError, WrongStateError
from core.models import Account, CatalogProduct, Purpose, Role

MAX_LISTINGS = 20


@dataclass(frozen=True)
class Entry:
    id: UUID
    listing: CatalogProduct | None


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


def _saved(owner: Account) -> dict[str, str]:
    if owner.service_shortlist_ct is None:
        return {}
    grant = authorize(owner, owner, Purpose.SERVICE_SHORTLIST)
    raw = unseal(grant, owner, _location(owner), bytes(owner.service_shortlist_ct))
    values: dict[str, str] = json.loads(raw)
    return values


def _store(owner: Account, saved: dict[str, str]) -> None:
    owner.service_shortlist_ct = (
        seal(owner, _location(owner), json.dumps(saved).encode()) if saved else None
    )
    owner.save(update_fields=["service_shortlist_ct"])


def entries(actor: Account) -> list[Entry]:
    saved = _saved(_owner(actor))
    listings = marketplace.browse(None, services=True).in_bulk(saved)
    entries = []
    for key, revision in saved.items():
        identity = UUID(key)
        listing = listings.get(identity)
        if listing is not None and marketplace.review_revision(listing) != revision:
            listing = None
        entries.append(Entry(identity, listing))
    return entries


@transaction.atomic
def save(actor: Account, identity: UUID, revision: str) -> None:
    owner = _owner(actor, lock=True)
    listing = (
        marketplace.browse(None, services=True).select_for_update().filter(pk=identity).first()
    )
    if listing is None:
        raise NotFoundError
    if marketplace.review_revision(listing) != revision:
        raise WrongStateError
    saved = _saved(owner)
    key = str(identity)
    if key not in saved and len(saved) >= MAX_LISTINGS:
        raise WrongStateError
    if saved.get(key) != revision:
        saved[key] = revision
        _store(owner, saved)


@transaction.atomic
def remove(actor: Account, identity: UUID) -> None:
    owner = _owner(actor, lock=True)
    saved = _saved(owner)
    if saved.pop(str(identity), None) is not None:
        _store(owner, saved)
