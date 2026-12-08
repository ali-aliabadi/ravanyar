"""Consented academic discussion suggestions and thresholded organizer display."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import Count, QuerySet
from django.utils import timezone

from core import workshops
from core.access import active_workshop_seats, authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError, OutdatedVersionError
from core.models import Account, Purpose, Role, Workshop, WorkshopRegistration
from core.models.workshop import DISCUSSION_CLEARED
from core.verification import require_role

VERSION = "workshop-discussion-draft-1"
MIN_GROUP = 5


class Topic(StrEnum):
    OBSERVATIONS = "observations"
    HYPOTHESES = "hypotheses"
    METHODS = "methods"
    EVIDENCE = "evidence"


@dataclass(frozen=True)
class Choice:
    can_share: bool
    topic: Topic | None = None
    shared_at: datetime | None = None
    version: str = VERSION


def _location(seat: WorkshopRegistration) -> bytes:
    return aad("core_workshopregistration", "discussion_topic", UUID(int=seat.pk))


def _index(identity: UUID, topic: Topic) -> str:
    return blind_index(f"workshop-discussion:{identity}:{topic}")


def _own(client: Account, identity: UUID) -> QuerySet[WorkshopRegistration]:
    require_role(client, Role.CLIENT)
    return WorkshopRegistration.objects.filter(
        client=client, client__is_active=True, workshop_id=identity
    )


def _eligible(client: Account, identity: UUID) -> QuerySet[WorkshopRegistration]:
    return (
        active_workshop_seats(client)
        .filter(workshop_id=identity)
        .exclude(workshop__study_case="", workshop__research_reading="")
    )


def choice(client: Account, identity: UUID) -> Choice:
    seat = _own(client, identity).select_related("client").first()
    if seat is None:
        raise NotFoundError
    eligible = _eligible(client, identity).exists()
    if seat.discussion_topic_ct is None or seat.discussion_version != VERSION:
        return Choice(eligible)
    grant = authorize(client, seat.client, Purpose.WORKSHOP_DISCUSSION, resource=identity)
    raw = unseal(grant, seat.client, _location(seat), bytes(seat.discussion_topic_ct))
    return Choice(eligible, Topic(raw.decode()), seat.discussion_shared_at)


@transaction.atomic
def share(client: Account, identity: UUID, version: str, topic: Topic) -> None:
    require_role(client, Role.CLIENT)
    if version != VERSION:
        raise OutdatedVersionError
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None or not Workshop.objects.select_for_update().filter(pk=identity).exists():
        raise NotFoundError
    seat = _eligible(owner, identity).first()
    if seat is None:
        raise NotFoundError
    index = _index(identity, topic)
    if seat.discussion_version == VERSION and seat.discussion_topic_index == index:
        return
    WorkshopRegistration.objects.filter(pk=seat.pk).update(
        discussion_topic_ct=seal(owner, _location(seat), topic.encode()),
        discussion_topic_index=index,
        discussion_version=version,
        discussion_shared_at=timezone.now(),
    )


def withdraw(client: Account, identity: UUID) -> None:
    if not _own(client, identity).update(**DISCUSSION_CLEARED):
        raise NotFoundError


def topics(organizer: Account, identity: UUID) -> list[Topic]:
    require_role(organizer, Role.THERAPIST)
    active = (
        workshops.published()
        .filter(pk=identity, organizer=organizer, end_at__gt=timezone.now())
        .exclude(study_case="", research_reading="")
    )
    if not active.exists():
        raise NotFoundError
    qualified = set(
        WorkshopRegistration.objects.filter(
            workshop__in=active,
            client__is_active=True,
            client__role=Role.CLIENT,
            cancelled_at=None,
            discussion_version=VERSION,
            discussion_topic_ct__isnull=False,
            discussion_shared_at__isnull=False,
        )
        .values("discussion_topic_index")
        .annotate(size=Count("pk"))
        .filter(size__gte=MIN_GROUP)
        .values_list("discussion_topic_index", flat=True)
    )
    return [topic for topic in Topic if _index(identity, topic) in qualified]
