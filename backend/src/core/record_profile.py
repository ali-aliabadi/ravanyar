"""Client-supplied information in the private record."""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from django.core.paginator import Paginator
from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, RecordProfileChange, Role
from core.verification import require_role


@dataclass(frozen=True)
class Details:
    goals: str = ""
    background: str = ""
    medications: str = ""


type ProfileField = Literal["goals", "background", "medications"]
FIELDS: tuple[ProfileField, ...] = ("goals", "background", "medications")


@dataclass(frozen=True)
class ProfileChange:
    id: UUID
    changed_at: datetime
    cleared: dict[ProfileField, bool]


def _location(owner: Account) -> bytes:
    return aad("core_account", "record_profile", owner.pk)


def _event_location(event_id: UUID) -> bytes:
    return aad("core_recordprofilechange", "fields", event_id)


def read(owner: Account) -> Details:
    require_role(owner, Role.CLIENT)
    if owner.record_profile_ct is None:
        return Details()
    grant = authorize(owner, owner, Purpose.RECORD_PROFILE)
    data = unseal(grant, owner, _location(owner), bytes(owner.record_profile_ct))
    return Details(**json.loads(data))


def history(owner: Account, number: int) -> tuple[list[ProfileChange], int]:
    require_role(owner, Role.CLIENT)
    events = RecordProfileChange.objects.filter(owner=owner, owner__is_active=True).order_by(
        "-changed_at", "-id"
    )
    page = Paginator(events, 20).get_page(number)
    if not page.object_list:
        return [], page.paginator.count
    grant = authorize(owner, owner, Purpose.RECORD_PROFILE)
    items = [
        ProfileChange(
            event.pk,
            event.changed_at,
            json.loads(unseal(grant, owner, _event_location(event.pk), bytes(event.fields_ct))),
        )
        for event in page.object_list
    ]
    return items, page.paginator.count


def forget_history(owner: Account) -> None:
    RecordProfileChange.objects.filter(owner=owner).delete()


@transaction.atomic
def write(owner: Account, details: Details) -> None:
    require_role(owner, Role.CLIENT)
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    values = asdict(details)
    if not any(values.values()):
        client.record_profile_ct = None
        client.save(update_fields=["record_profile_ct"])
        forget_history(client)
        return
    previous = asdict(read(client))
    cleared = {name: not values[name] for name in FIELDS if values[name] != previous[name]}
    if not cleared:
        return
    client.record_profile_ct = seal(
        client, _location(client), json.dumps(values, ensure_ascii=False).encode()
    )
    client.save(update_fields=["record_profile_ct"])
    event = RecordProfileChange(owner=client)
    event.fields_ct = seal(client, _event_location(event.pk), json.dumps(cleared).encode())
    event.save()
