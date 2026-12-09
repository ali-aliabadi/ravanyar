"""Public educational workshop listings owned by verified therapists."""

from dataclasses import asdict, dataclass
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Q, QuerySet, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from core import workshop_broadcast, workshop_payment_cancellations, zarinpal
from core.access import active_workshop_seats, authorize, handout_workshop_seats, seal, unseal
from core.crypto import aad, blind_index
from core.errors import AccessDeniedError, BadWorkshopTimeError, NotFoundError, WrongStateError
from core.models import (
    Account,
    CheckoutStatus,
    Delivery,
    Purpose,
    Review,
    Role,
    Workshop,
    WorkshopAudience,
    WorkshopCheckout,
    WorkshopRegistration,
    WorkshopUsefulnessReceipt,
)
from core.models.workshop import DISCUSSION_CLEARED, WorkshopTurn
from core.planner_dates import tehran_date
from core.verification import require_role


@dataclass(frozen=True)
class Details:
    title: str
    description: str
    delivery: Delivery
    start_at: datetime
    end_at: datetime
    capacity: int
    group_size: int | None = None
    price_rial: int | None = None
    objectives: list[str] | None = None
    audience: WorkshopAudience | None = None


@dataclass(frozen=True)
class Handout:
    text: str
    due_on: date | None


@dataclass(frozen=True)
class HandoutFollowUp:
    text: str
    revision: str | None
    completed: bool
    due_on: date | None


def published() -> QuerySet[Workshop]:
    return Workshop.objects.filter(
        published_at__isnull=False,
        organizer__is_active=True,
        organizer__therapist_profile__status=Review.APPROVED,
    )


def available() -> QuerySet[Workshop]:
    return published().filter(start_at__gt=timezone.now())


def checkout_holds(now: datetime) -> QuerySet[WorkshopCheckout]:
    return WorkshopCheckout.objects.filter(
        status=CheckoutStatus.PENDING, expires_at__gt=now, publication=F("workshop__published_at")
    )


def demo_checkout_available(client: Account) -> bool:
    return (
        settings.PRELAUNCH
        and zarinpal.workshop_mode() is None
        and any(client.phone_index == blind_index(phone) for phone in settings.TEST_PHONES)
    )


def public_rows(
    client: Account,
    audience: WorkshopAudience | None = None,
    *,
    study_only: bool = False,
    reading_only: bool = False,
) -> QuerySet[Workshop]:
    require_role(client, Role.CLIENT)
    current = WorkshopRegistration.objects.filter(
        workshop_id=OuterRef("pk"), client=client, cancelled_at=None
    )
    holds = checkout_holds(timezone.now()).filter(workshop_id=OuterRef("pk"))
    held_count = holds.values("workshop_id").annotate(total=Count("pk")).values("total")
    listings = available()
    if audience is not None:
        listings = listings.filter(audience=audience)
    if study_only:
        listings = listings.exclude(study_case="")
    if reading_only:
        listings = listings.exclude(research_reading="")
    return (
        listings.annotate(
            registered=Exists(current),
            checkout_on_hold=Exists(holds.filter(client=client)),
            demo_checkout_available=Value(demo_checkout_available(client)),
            seats_remaining=F("capacity")
            - Count("registrations", filter=Q(registrations__cancelled_at=None))
            - Coalesce(Subquery(held_count), 0),
        )
        .select_related("organizer__therapist_profile")
        .defer(
            "instructions_ct",
            "handout_ct",
            "breakout_ct",
            "discussion_recap_ct",
            "usefulness_tally_ct",
        )
        .order_by("start_at", "id")
    )


def _mine(owner: Account) -> QuerySet[Workshop]:
    require_role(owner, Role.THERAPIST)
    return Workshop.objects.filter(organizer=owner, organizer__is_active=True)


def owner_rows(owner: Account) -> QuerySet[Workshop]:
    return (
        _mine(owner)
        .defer(
            "instructions_ct",
            "handout_ct",
            "breakout_ct",
            "discussion_recap_ct",
            "usefulness_tally_ct",
        )
        .order_by("-start_at", "-id")
    )


def _approved(owner: Account) -> None:
    require_role(owner, Role.THERAPIST)
    if (
        not Account.objects.select_for_update(of=("self",))
        .filter(pk=owner.pk, is_active=True, therapist_profile__status=Review.APPROVED)
        .first()
    ):
        raise AccessDeniedError


def _one(owner: Account, identity: UUID) -> Workshop:
    workshop = _mine(owner).select_for_update(of=("self",)).filter(pk=identity).first()
    if workshop is None:
        raise NotFoundError
    return workshop


def _valid_time(start: datetime, end: datetime) -> None:
    if start <= timezone.now() or end <= start:
        raise BadWorkshopTimeError


@transaction.atomic
def save(
    owner: Account, details: Details, identity: UUID | None = None, *, keep_price: bool = False
) -> UUID:
    _approved(owner)
    _valid_time(details.start_at, details.end_at)
    values = asdict(details)
    if identity is None:
        values["objectives"] = details.objectives or []
        values["audience"] = details.audience or WorkshopAudience.GENERAL
        return Workshop.objects.create(organizer=owner, **values).pk
    workshop = _one(owner, identity)
    if workshop.published_at is not None or workshop.registrations.exists():
        raise WrongStateError
    duration = (details.end_at - details.start_at).total_seconds()
    if workshop.agenda and workshop.agenda[-1]["minutes_after_start"] * 60 >= duration:
        raise WrongStateError
    if keep_price:
        values.pop("price_rial")
    if details.objectives is None:
        values.pop("objectives")
    if details.audience is None:
        values.pop("audience")
    end_on = tehran_date(details.end_at)
    if workshop.handout_due_on is not None and workshop.handout_due_on < end_on:
        values["handout_due_on"] = None
    Workshop.objects.filter(pk=identity).update(**values)
    return identity


@transaction.atomic
def set_academic_material(
    owner: Account,
    identity: UUID,
    field: Literal["study_case", "research_reading"],
    value: str | None,
) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    if (
        workshop.published_at is not None
        or workshop.start_at <= timezone.now()
        or workshop.registrations.exists()
    ):
        raise WrongStateError
    setattr(workshop, field, value or "")
    workshop.save(update_fields=[field])


@transaction.atomic
def publish(owner: Account, identity: UUID) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    _valid_time(workshop.start_at, workshop.end_at)
    if workshop.published_at is None:
        if workshop.registrations.exists():
            raise WrongStateError
        workshop.published_at = timezone.now()
        workshop.save(update_fields=["published_at"])


@transaction.atomic
def withdraw(owner: Account, identity: UUID) -> None:
    workshop = _one(owner, identity)
    if workshop.published_at is not None:
        workshop_broadcast.finish_locked(workshop)
        now = timezone.now()
        if workshop.start_at > now:
            workshop_payment_cancellations.record_locked(workshop, now)
        workshop.published_at = None
        workshop.breakout_round_ends_at = None
        workshop.discussion_recap_ct = None
        workshop.usefulness_tally_ct = None
        workshop.save(
            update_fields=[
                "published_at",
                "breakout_round_ends_at",
                "discussion_recap_ct",
                "usefulness_tally_ct",
            ]
        )
        WorkshopUsefulnessReceipt.objects.filter(workshop=workshop).delete()
        workshop.registrations.update(
            roster_name_ct=None, roster_version="", roster_shared_at=None, **DISCUSSION_CLEARED
        )
        WorkshopTurn.objects.filter(registration__workshop=workshop).delete()


def _instructions_location(workshop: Workshop) -> bytes:
    return aad("core_workshop", "instructions", workshop.pk)


def _handout_location(workshop: Workshop) -> bytes:
    return aad("core_workshop", "handout", workshop.pk)


def _open_instructions(actor: Account, workshop: Workshop) -> str:
    owner = workshop.organizer
    grant = authorize(actor, owner, Purpose.WORKSHOP_INSTRUCTIONS, resource=workshop.pk)
    if workshop.instructions_ct is None:
        return ""
    return unseal(
        grant, owner, _instructions_location(workshop), bytes(workshop.instructions_ct)
    ).decode()


def _own_approved(owner: Account, identity: UUID) -> Workshop:
    workshop = (
        _mine(owner)
        .filter(pk=identity, organizer__therapist_profile__status=Review.APPROVED)
        .select_related("organizer")
        .first()
    )
    if workshop is None:
        raise NotFoundError
    return workshop


def own_instructions(owner: Account, identity: UUID) -> str:
    return _open_instructions(owner, _own_approved(owner, identity))


def attendee_instructions(client: Account, identity: UUID) -> str:
    require_role(client, Role.CLIENT)
    seat = (
        active_workshop_seats(client)
        .filter(workshop_id=identity)
        .select_related("workshop__organizer")
        .first()
    )
    if seat is None:
        raise NotFoundError
    return _open_instructions(client, seat.workshop)


@transaction.atomic
def write_instructions(owner: Account, identity: UUID, text: str) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    if workshop.end_at <= timezone.now():
        raise WrongStateError
    workshop.instructions_ct = (
        seal(workshop.organizer, _instructions_location(workshop), text.encode()) if text else None
    )
    workshop.save(update_fields=["instructions_ct"])


def _open_handout(actor: Account, workshop: Workshop) -> str:
    owner = workshop.organizer
    grant = authorize(actor, owner, Purpose.WORKSHOP_HANDOUT, resource=workshop.pk)
    if workshop.handout_ct is None:
        return ""
    return unseal(grant, owner, _handout_location(workshop), bytes(workshop.handout_ct)).decode()


def own_handout(owner: Account, identity: UUID) -> Handout:
    workshop = _own_approved(owner, identity)
    return Handout(_open_handout(owner, workshop), workshop.handout_due_on)


def attendee_handout(client: Account, identity: UUID) -> str:
    require_role(client, Role.CLIENT)
    seat = (
        handout_workshop_seats(client)
        .filter(workshop_id=identity)
        .select_related("workshop__organizer")
        .first()
    )
    if seat is None:
        raise NotFoundError
    return _open_handout(client, seat.workshop)


def _follow_up_seats(client: Account, identity: UUID) -> QuerySet[WorkshopRegistration]:
    require_role(client, Role.CLIENT)
    return (
        handout_workshop_seats(client)
        .filter(
            workshop_id=identity, workshop__end_at__lte=timezone.now(), attended_at__isnull=False
        )
        .select_related("workshop__organizer")
    )


def _handout_revision(seat: WorkshopRegistration) -> str | None:
    encrypted = seat.workshop.handout_ct
    return (
        blind_index(f"workshop-follow-up:{seat.pk}:{bytes(encrypted).hex()}") if encrypted else None
    )


def attendee_follow_up(client: Account, identity: UUID) -> HandoutFollowUp:
    seat = _follow_up_seats(client, identity).first()
    if seat is None:
        raise NotFoundError
    version = _handout_revision(seat)
    return HandoutFollowUp(
        _open_handout(client, seat.workshop),
        version,
        version == seat.completed_handout,
        seat.workshop.handout_due_on,
    )


@transaction.atomic
def complete_handout(client: Account, identity: UUID, revision: str, completed: bool) -> None:
    seat = _follow_up_seats(client, identity).select_for_update(of=("self", "workshop")).first()
    if seat is None:
        raise NotFoundError
    if revision != _handout_revision(seat):
        raise WrongStateError
    seat.completed_handout = revision if completed else ""
    seat.save(update_fields=["completed_handout"])


@transaction.atomic
def write_handout(
    owner: Account, identity: UUID, text: str, *, due_on: date | None, update_due: bool
) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    if not text:
        workshop.handout_due_on = None
    elif update_due:
        if due_on is not None and due_on < tehran_date(workshop.end_at):
            raise WrongStateError
        workshop.handout_due_on = due_on
    if text != _open_handout(owner, workshop):
        workshop.handout_ct = (
            seal(workshop.organizer, _handout_location(workshop), text.encode()) if text else None
        )
    workshop.save(update_fields=["handout_ct", "handout_due_on"])


def _require_recap_workshop(workshop: Workshop) -> None:
    if (
        workshop.published_at is None
        or workshop.end_at > timezone.now()
        or not (workshop.study_case or workshop.research_reading)
    ):
        raise NotFoundError


def _recap_location(workshop: Workshop) -> bytes:
    return aad("core_workshop", "discussion_recap", workshop.pk)


def _open_recap(actor: Account, workshop: Workshop) -> str:
    _require_recap_workshop(workshop)
    owner = workshop.organizer
    grant = authorize(actor, owner, Purpose.WORKSHOP_HANDOUT, resource=workshop.pk)
    encrypted = workshop.discussion_recap_ct
    return (
        unseal(grant, owner, _recap_location(workshop), bytes(encrypted)).decode()
        if encrypted
        else ""
    )


def own_recap(owner: Account, identity: UUID) -> str:
    return _open_recap(owner, _own_approved(owner, identity))


def attendee_recap(client: Account, identity: UUID) -> str:
    seat = _follow_up_seats(client, identity).first()
    if seat is None:
        raise NotFoundError
    return _open_recap(client, seat.workshop)


@transaction.atomic
def write_recap(owner: Account, identity: UUID, text: str) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    _require_recap_workshop(workshop)
    workshop.discussion_recap_ct = (
        seal(workshop.organizer, _recap_location(workshop), text.encode()) if text else None
    )
    workshop.save(update_fields=["discussion_recap_ct"])


def forget(owner: Account) -> None:
    workshop_broadcast.forget(owner)
    WorkshopCheckout.objects.filter(client=owner).delete()
    WorkshopUsefulnessReceipt.objects.filter(workshop__organizer=owner).delete()
    WorkshopTurn.objects.filter(registration__workshop__organizer=owner).delete()
    WorkshopRegistration.objects.filter(workshop__organizer=owner).update(
        roster_name_ct=None, roster_version="", roster_shared_at=None, **DISCUSSION_CLEARED
    )
    seats = WorkshopRegistration.objects.filter(client=owner)
    prior = list(seats.values_list("workshop_id", flat=True))
    seats.delete()
    Workshop.objects.filter(organizer=owner).update(
        published_at=None,
        instructions_ct=None,
        handout_ct=None,
        handout_due_on=None,
        usefulness_tally_ct=None,
        discussion_recap_ct=None,
        breakout_ct=None,
        breakout_round_ends_at=None,
    )
    Workshop.objects.filter(registrations__isnull=True).filter(
        Q(organizer=owner) | Q(pk__in=prior, organizer__is_active=False)
    ).delete()
