"""Private study marks for the learner's educational case and research library."""

import json

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role, StudyCase, WorkshopReading
from core.verification import require_role

type Material = StudyCase | WorkshopReading


def _location(owner: Account) -> bytes:
    return aad("core_account", "academic_study", owner.pk)


def studied(owner: Account) -> list[Material]:
    require_role(owner, Role.CLIENT)
    if owner.academic_study_ct is None:
        return []
    grant = authorize(owner, owner, Purpose.EXPLORE)
    raw = unseal(grant, owner, _location(owner), bytes(owner.academic_study_ct))
    saved = json.loads(raw)
    return [item for item in (*StudyCase, *WorkshopReading) if item in saved]


@transaction.atomic
def set_studied(owner: Account, material: Material, complete: bool) -> None:
    require_role(owner, Role.CLIENT)
    client = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if client is None:
        raise NotFoundError
    marks = set(studied(client))
    if complete:
        marks.add(material)
    else:
        marks.discard(material)
    client.academic_study_ct = (
        seal(client, _location(client), json.dumps(sorted(marks)).encode()) if marks else None
    )
    client.save(update_fields=["academic_study_ct"])
