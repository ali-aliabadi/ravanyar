"""Owner-held shortlist for professional directory listings."""

import json
from datetime import datetime, time, timedelta
from typing import Literal, NotRequired, TypedDict
from uuid import UUID, uuid4

from django.conf import settings
from django.db import transaction

from core import marketplace
from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import AccessDeniedError, NotFoundError, WrongStateError
from core.models import Account, CatalogProduct, Purpose, Role
from core.planner_dates import at_tehran_time, tehran_today

MAX_LISTINGS = 20
type Progress = Literal["saved", "contacted", "completed"]


class FollowUpPlan(TypedDict):
    quoted_rial: int | None
    follow_up_on: str | None


class DemoReservation(TypedDict):
    id: str
    starts_at: str
    state: Literal["reserved", "cancelled"]


class FollowUp(TypedDict):
    revision: str
    status: Progress
    plan: NotRequired[FollowUpPlan]
    demo_reservation: NotRequired[DemoReservation]


type Saved = dict[str, str | FollowUp]


class Entry(TypedDict):
    id: UUID
    listing: CatalogProduct | None
    status: Progress
    plan: NotRequired[FollowUpPlan]
    demo_slots: NotRequired[list[str]]
    demo_reservation: NotRequired[DemoReservation]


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


def _demo_enabled(owner: Account) -> bool:
    return bool(settings.PRELAUNCH) and any(
        owner.phone_index == blind_index(phone) for phone in settings.TEST_PHONES
    )


def _sample_slots() -> list[datetime]:
    today = tehran_today()
    return [at_tehran_time(today + timedelta(days=days), time(15)) for days in (1, 2)]


def entries(actor: Account) -> list[Entry]:
    owner = _owner(actor)
    saved = _saved(owner)
    listings = marketplace.browse(None, services=True).in_bulk(saved)
    slots = [slot.isoformat() for slot in _sample_slots()] if _demo_enabled(owner) else []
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
        if listing is not None and slots:
            entry["demo_slots"] = slots
            if "demo_reservation" in follow_up:
                entry["demo_reservation"] = follow_up["demo_reservation"]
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
        saved[key] = (
            revision
            if status == "saved" and not {"plan", "demo_reservation"} & updated.keys()
            else updated
        )
        _store(owner, saved)


def _demo_saved(actor: Account, identity: UUID) -> tuple[Account, Saved, FollowUp]:
    owner = _owner(actor, lock=True)
    if not _demo_enabled(owner):
        raise AccessDeniedError
    saved = _saved(owner)
    value = saved.get(str(identity))
    if value is None:
        raise NotFoundError
    follow_up = _follow_up(value)
    _require_current_listing(identity, follow_up["revision"])
    return owner, saved, follow_up


@transaction.atomic
def reserve_demo(actor: Account, identity: UUID, revision: str, starts_at: datetime) -> None:
    owner, saved, follow_up = _demo_saved(actor, identity)
    if revision != follow_up["revision"]:
        raise WrongStateError
    existing = follow_up.get("demo_reservation")
    if existing is not None and existing["state"] == "reserved":
        if starts_at == datetime.fromisoformat(existing["starts_at"]):
            return
        raise WrongStateError
    sample = next((slot for slot in _sample_slots() if slot == starts_at), None)
    if sample is None:
        raise WrongStateError
    follow_up["demo_reservation"] = {
        "id": str(uuid4()),
        "starts_at": sample.isoformat(),
        "state": "reserved",
    }
    saved[str(identity)] = follow_up
    _store(owner, saved)


@transaction.atomic
def cancel_demo(actor: Account, identity: UUID, reservation: UUID) -> None:
    owner, saved, follow_up = _demo_saved(actor, identity)
    existing = follow_up.get("demo_reservation")
    if existing is None or existing["id"] != str(reservation):
        raise NotFoundError
    if existing["state"] == "reserved":
        existing["state"] = "cancelled"
        _store(owner, saved)


@transaction.atomic
def remove(actor: Account, identity: UUID) -> None:
    owner = _owner(actor, lock=True)
    saved = _saved(owner)
    if saved.pop(str(identity), None) is not None:
        _store(owner, saved)
