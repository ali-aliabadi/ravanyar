"""Show a client the journal and referral permissions currently in effect."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import cast
from uuid import UUID

from django.core.paginator import Paginator
from django.db.models import DateTimeField, F, Model, QuerySet, Value

from core.access import authorize, open_journal_shares, open_referrals
from core.models import Account, Purpose, Role
from core.verification import require_role


class Kind(StrEnum):
    JOURNAL = "journal"
    REFERRAL = "referral"


@dataclass(frozen=True)
class Share:
    id: UUID
    kind: Kind
    resource_id: UUID
    recipient: str
    given_at: datetime | None
    expires_at: datetime | None


def for_client(client: Account, number: int) -> tuple[list[Share], int]:
    require_role(client, Role.CLIENT)
    authorize(client, client, Purpose.RECORD_TIMELINE)
    journal = (
        open_journal_shares()
        .filter(entry__owner=client)
        .order_by()
        .annotate(
            share_kind=Value(Kind.JOURNAL.value),
            share_resource=F("entry_id"),
            share_recipient=F("booking__slot__therapist__therapist_profile__display_name"),
            share_given_at=F("given_at"),
            share_expires_at=Value(None, output_field=DateTimeField()),
        )
    )
    referrals = (
        open_referrals()
        .filter(booking__client=client)
        .order_by()
        .annotate(
            share_kind=Value(Kind.REFERRAL.value),
            share_resource=F("pk"),
            share_recipient=F("recipient__therapist_profile__display_name"),
            share_given_at=F("shared_at"),
            share_expires_at=F("expires_at"),
        )
    )
    fields = (
        "pk",
        "share_kind",
        "share_resource",
        "share_recipient",
        "share_given_at",
        "share_expires_at",
    )
    shares = journal.values_list(*fields).union(referrals.values_list(*fields), all=True)
    ordered = cast(
        "QuerySet[Model, tuple[UUID, str, UUID, str, datetime | None, datetime | None]]",
        shares.order_by("-share_given_at", "share_kind", "pk"),
    )
    page = Paginator(ordered, 20).get_page(number)
    items = [
        Share(identity, Kind(kind), resource, recipient, given_at, expires_at)
        for identity, kind, resource, recipient, given_at, expires_at in page.object_list
    ]
    return items, page.paginator.count
