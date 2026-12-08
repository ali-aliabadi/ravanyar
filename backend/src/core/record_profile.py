"""Client-supplied information in the private record."""

import json
from dataclasses import asdict, dataclass

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role
from core.verification import require_role


@dataclass(frozen=True)
class Details:
    goals: str = ""
    background: str = ""
    medications: str = ""


def _location(owner: Account) -> bytes:
    return aad("core_account", "record_profile", owner.pk)


def read(owner: Account) -> Details:
    require_role(owner, Role.CLIENT)
    if owner.record_profile_ct is None:
        return Details()
    grant = authorize(owner, owner, Purpose.RECORD_PROFILE)
    data = unseal(grant, owner, _location(owner), bytes(owner.record_profile_ct))
    return Details(**json.loads(data))


@transaction.atomic
def write(owner: Account, details: Details) -> None:
    require_role(owner, Role.CLIENT)
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    values = asdict(details)
    client.record_profile_ct = (
        seal(client, _location(client), json.dumps(values, ensure_ascii=False).encode())
        if any(values.values())
        else None
    )
    client.save(update_fields=["record_profile_ct"])
