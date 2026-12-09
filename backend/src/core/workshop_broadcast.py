"""Live educational workshop access and room lifecycle."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core import rooms
from core.crypto import blind_index
from core.errors import AccessDeniedError, NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, Delivery, Review, Role, Workshop, WorkshopRegistration

VERSION = "workshop-broadcast-draft-1"
NOTICE = (
    "صدا و تصویری که فعال می‌کنید به‌صورت زنده برای شرکت‌کنندگان ثبت‌نام‌شده پخش می‌شود. "
    "اطلاعات خصوصی را پخش نکنید. ضبط در روانیار فعال نیست. هر زمان می‌توانید پخش را پایان دهید."
)


@dataclass(frozen=True)
class Grant:
    token: str
    closes_at: datetime


def _locked(identity: UUID, *, organizer: Account | None = None) -> Workshop:
    workshops = Workshop.objects.select_for_update().filter(pk=identity)
    if organizer is not None:
        workshops = workshops.filter(organizer=organizer)
    workshop = workshops.first()
    if workshop is None:
        raise NotFoundError
    return workshop


def _require_owner_role(owner: Account) -> None:
    if owner.role != Role.THERAPIST:
        raise AccessDeniedError


def _open_window(workshop: Workshop, now: datetime) -> bool:
    return (
        workshop.published_at is not None
        and workshop.delivery in (Delivery.ONLINE, Delivery.HYBRID)
        and workshop.broadcast_finished_at is None
        and workshop.start_at <= now < workshop.end_at
    )


def _grant(workshop: Workshop, identity: str, role: Literal["organizer", "viewer"]) -> Grant:
    room = workshop.broadcast_id
    if room is None:
        raise WrongStateError
    expires = min(workshop.end_at, timezone.now() + timedelta(minutes=1))
    return Grant(rooms.token(identity, room, expires, workshop_role=role), workshop.end_at)


@transaction.atomic
def start(owner: Account, identity: UUID, version: str) -> Grant:
    _require_owner_role(owner)
    if (
        not Account.objects.select_for_update(of=("self",))
        .filter(pk=owner.pk, is_active=True, therapist_profile__status=Review.APPROVED)
        .first()
    ):
        raise AccessDeniedError
    workshop = _locked(identity, organizer=owner)
    now = timezone.now()
    if not _open_window(workshop, now):
        raise WrongStateError
    if version != VERSION:
        raise OutdatedVersionError
    if workshop.broadcast_id is None:
        workshop.broadcast_id = uuid4()
        workshop.broadcast_started_at = now
        workshop.broadcast_version = version
        workshop.save(update_fields=["broadcast_id", "broadcast_started_at", "broadcast_version"])
    rooms.provision(workshop.broadcast_id, workshop.end_at, capacity=workshop.capacity + 1)
    return _grant(workshop, "organizer", "organizer")


@transaction.atomic
def watch(viewer: Account, identity: UUID) -> Grant:
    if viewer.role != Role.CLIENT:
        raise AccessDeniedError
    if not Account.objects.select_for_update().filter(pk=viewer.pk, is_active=True).first():
        raise NotFoundError
    workshop = _locked(identity)
    seat = workshop.registrations.filter(client=viewer, cancelled_at=None).first()
    if (
        seat is None
        or not Account.objects.filter(
            pk=workshop.organizer_id, is_active=True, therapist_profile__status=Review.APPROVED
        ).exists()
    ):
        raise NotFoundError
    if not _open_window(workshop, timezone.now()) or workshop.broadcast_id is None:
        raise WrongStateError
    alias = blind_index(f"workshop-video:{workshop.broadcast_id}:{seat.pk}")
    return _grant(workshop, alias, "viewer")


def finish_locked(workshop: Workshop) -> None:
    room = workshop.broadcast_id
    if room is not None and workshop.broadcast_finished_at is None:
        workshop.broadcast_finished_at = timezone.now()
        workshop.save(update_fields=["broadcast_finished_at"])
        rooms.close_after_commit(room)


@transaction.atomic
def finish(owner: Account, identity: UUID) -> None:
    _require_owner_role(owner)
    finish_locked(_locked(identity, organizer=owner))


def close_for_organizer(owner: Account) -> None:
    active = Workshop.objects.select_for_update().filter(
        organizer=owner, broadcast_id__isnull=False, broadcast_finished_at=None
    )
    for workshop in active.order_by("pk"):
        finish_locked(workshop)


def forget(account: Account) -> None:
    seats = WorkshopRegistration.objects.filter(client=account, cancelled_at=None)
    affected = (
        Workshop.objects.select_for_update()
        .filter(Q(organizer=account) | Q(pk__in=seats.values("workshop_id")))
        .exclude(broadcast_id=None)
        .order_by("pk")
    )
    for workshop in affected:
        room = workshop.broadcast_id
        if room is None:
            continue
        if workshop.broadcast_finished_at is None:
            rooms.close_after_commit(room)
        workshop.broadcast_id = None
        workshop.broadcast_started_at = None
        workshop.broadcast_version = ""
        workshop.save(update_fields=["broadcast_id", "broadcast_started_at", "broadcast_version"])
