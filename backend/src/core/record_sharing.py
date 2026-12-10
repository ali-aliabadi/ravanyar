"""Show a client the journal and referral permissions currently in effect."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import cast
from uuid import UUID

from django.core.paginator import Paginator
from django.db.models import DateTimeField, F, Model, QuerySet, Value

from core import referral_goals
from core.access import (
    authorize,
    open_journal_shares,
    open_opinion_shares,
    open_referrals,
    open_session_feedback_shares,
)
from core.models import Account, Purpose, Role
from core.verification import require_role


class Kind(StrEnum):
    JOURNAL = "journal"
    JOURNAL_VOICE = "journal_voice"
    REFERRAL = "referral"
    REFERRAL_GOALS = "referral_goals"
    WRITTEN_OPINION = "written_opinion"
    SESSION_RATING = "session_rating"


@dataclass(frozen=True)
class Share:
    id: UUID
    kind: Kind
    resource_id: UUID
    recipient: str
    given_at: datetime | None
    expires_at: datetime | None


def _projection(
    source: QuerySet[Model],
    kind: Kind,
    *,
    given_at: str,
    therapist: str,
    resource: str = "pk",
    expires: bool = False,
) -> QuerySet[Model, tuple[UUID, str, UUID, str, datetime | None, datetime | None]]:
    rows = (
        source.order_by()
        .annotate(
            share_kind=Value(kind.value),
            share_resource=F(resource),
            share_recipient=F(f"{therapist}__therapist_profile__display_name"),
            share_given_at=F(given_at),
            share_expires_at=F("expires_at")
            if expires
            else Value(None, output_field=DateTimeField()),
        )
        .values_list(
            "pk",
            "share_kind",
            "share_resource",
            "share_recipient",
            "share_given_at",
            "share_expires_at",
        )
    )
    return cast(
        "QuerySet[Model, tuple[UUID, str, UUID, str, datetime | None, datetime | None]]", rows
    )


def for_client(client: Account, number: int) -> tuple[list[Share], int]:
    require_role(client, Role.CLIENT)
    authorize(client, client, Purpose.RECORD_TIMELINE)
    treating = "booking__slot__therapist"
    referrals = open_referrals().filter(booking__client=client)
    shared_journal = open_journal_shares().filter(entry__owner=client)
    journals = _projection(
        shared_journal.filter(entry__audio_format__isnull=True),
        Kind.JOURNAL,
        given_at="given_at",
        therapist=treating,
        resource="entry_id",
        expires=True,
    )
    recordings = _projection(
        shared_journal.filter(entry__audio_format__isnull=False),
        Kind.JOURNAL_VOICE,
        given_at="given_at",
        therapist=treating,
        resource="entry_id",
        expires=True,
    )
    consents = _projection(
        referrals,
        Kind.REFERRAL,
        given_at="shared_at",
        therapist="recipient",
        expires=True,
    )
    goals = _projection(
        referrals.filter(
            goals_share_version=referral_goals.VERSION,
            goals_shared_at__isnull=False,
            goals_snapshot_ct__isnull=False,
        ),
        Kind.REFERRAL_GOALS,
        given_at="goals_shared_at",
        therapist="recipient",
        expires=True,
    )
    opinions = _projection(
        open_opinion_shares().filter(booking__client=client),
        Kind.WRITTEN_OPINION,
        given_at="opinion_shared_at",
        therapist=treating,
        expires=True,
    )
    ratings = _projection(
        open_session_feedback_shares().filter(booking__client=client),
        Kind.SESSION_RATING,
        given_at="shared_at",
        therapist=treating,
    )
    ordered = journals.union(recordings, consents, goals, opinions, ratings, all=True).order_by(
        "-share_given_at",
        "share_kind",
        "pk",
    )
    page = Paginator(ordered, 20).get_page(number)
    items = [
        Share(identity, Kind(kind), resource, recipient, given_at, expires_at)
        for identity, kind, resource, recipient, given_at, expires_at in page.object_list
    ]
    return items, page.paginator.count
