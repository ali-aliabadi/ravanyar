"""SPEC-0031: explicit, private marks on Explore catalog resources."""

import json
from enum import StrEnum

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role
from core.resources import ResourceId
from core.verification import require_role


class Feedback(StrEnum):
    HELPFUL = "helpful"
    NOT_HELPFUL = "not_helpful"


def _location(owner: Account) -> bytes:
    return aad("core_account", "reading_progress", owner.pk)


def get(owner: Account) -> dict[ResourceId, Feedback | None]:
    require_role(owner, Role.CLIENT)
    if owner.reading_progress_ct is None:
        return {}
    grant = authorize(owner, owner, Purpose.EXPLORE)
    raw = unseal(grant, owner, _location(owner), bytes(owner.reading_progress_ct))
    stored = json.loads(raw)
    return {
        identity: Feedback(stored[identity]) if stored[identity] is not None else None
        for identity in ResourceId
        if identity in stored
    }


@transaction.atomic
def update(owner: Account, identity: ResourceId, complete: bool, feedback: Feedback | None) -> None:
    require_role(owner, Role.CLIENT)
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    progress = get(client)
    if complete:
        progress[identity] = feedback
    else:
        progress.pop(identity, None)
    client.reading_progress_ct = (
        seal(client, _location(client), json.dumps(progress).encode()) if progress else None
    )
    client.save(update_fields=["reading_progress_ct"])
