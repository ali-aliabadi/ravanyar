"""Public educational workshop listings owned by verified therapists."""

from dataclasses import asdict, dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.errors import AccessDeniedError, BadWorkshopTimeError, NotFoundError, WrongStateError
from core.models import Account, Delivery, Review, Role, Workshop
from core.verification import require_role


@dataclass(frozen=True)
class Details:
    title: str
    description: str
    delivery: Delivery
    start_at: datetime
    end_at: datetime
    capacity: int


def public_rows(client: Account) -> QuerySet[Workshop]:
    require_role(client, Role.CLIENT)
    return (
        Workshop.objects.filter(
            published_at__isnull=False,
            start_at__gt=timezone.now(),
            organizer__is_active=True,
            organizer__therapist_profile__status=Review.APPROVED,
        )
        .select_related("organizer__therapist_profile")
        .order_by("start_at", "id")
    )


def _mine(owner: Account) -> QuerySet[Workshop]:
    require_role(owner, Role.THERAPIST)
    return Workshop.objects.filter(organizer=owner, organizer__is_active=True)


def owner_rows(owner: Account) -> QuerySet[Workshop]:
    return _mine(owner).order_by("-start_at", "-id")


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
def save(owner: Account, details: Details, identity: UUID | None = None) -> UUID:
    _approved(owner)
    _valid_time(details.start_at, details.end_at)
    values = asdict(details)
    if identity is None:
        return Workshop.objects.create(organizer=owner, **values).pk
    workshop = _one(owner, identity)
    if workshop.published_at is not None:
        raise WrongStateError
    Workshop.objects.filter(pk=identity).update(**values)
    return identity


@transaction.atomic
def publish(owner: Account, identity: UUID) -> None:
    _approved(owner)
    workshop = _one(owner, identity)
    _valid_time(workshop.start_at, workshop.end_at)
    if workshop.published_at is None:
        workshop.published_at = timezone.now()
        workshop.save(update_fields=["published_at"])


@transaction.atomic
def withdraw(owner: Account, identity: UUID) -> None:
    workshop = _one(owner, identity)
    if workshop.published_at is not None:
        workshop.published_at = None
        workshop.save(update_fields=["published_at"])


def forget(owner: Account) -> None:
    Workshop.objects.filter(organizer=owner).delete()
