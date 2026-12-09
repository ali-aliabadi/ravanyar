"""Private self-reported completion for purchased learning packs."""

from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from core.errors import NotFoundError, WrongStateError
from core.learning_pack_checkout import can_access_lesson, owned_purchase
from core.models import Account, PackPurchaseStatus, Role
from core.verification import require_role


@transaction.atomic
def mark(client: Account, identity: UUID, complete: bool) -> datetime | None:
    require_role(client, Role.CLIENT)
    if not Account.objects.select_for_update().filter(pk=client.pk, is_active=True).exists():
        raise NotFoundError
    row = owned_purchase(client, identity, lock=True)
    if row.status != PackPurchaseStatus.GRANTED:
        raise WrongStateError
    if complete == (row.completed_at is not None):
        return row.completed_at
    if complete and not can_access_lesson(row):
        raise WrongStateError
    row.completed_at = timezone.now() if complete else None
    row.save(update_fields=["completed_at"])
    return row.completed_at
