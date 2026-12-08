"""Private immutable draft snapshots of verified marketplace carts."""

import hmac
import json
from dataclasses import asdict
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet

from core import marketplace_cart
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, CatalogOrderDraft, Purpose, Role
from core.verification import require_role


def _location(draft: CatalogOrderDraft) -> bytes:
    return aad("core_catalogorderdraft", "snapshot", draft.pk)


def _owned(client: Account) -> QuerySet[CatalogOrderDraft]:
    require_role(client, Role.CLIENT)
    return CatalogOrderDraft.objects.filter(client=client, client__is_active=True)


@transaction.atomic
def create(client: Account, revision: str) -> UUID:
    require_role(client, Role.CLIENT)
    owner = (
        Account.objects.select_for_update()
        .filter(pk=client.pk, role=Role.CLIENT, is_active=True)
        .first()
    )
    if owner is None:
        raise NotFoundError
    existing = _owned(owner).filter(quote_index=revision).values_list("pk", flat=True).first()
    if existing is not None:
        return existing
    quote = marketplace_cart.quote(owner)
    if quote.revision is None or not hmac.compare_digest(quote.revision, revision):
        raise WrongStateError
    draft = CatalogOrderDraft(client=owner, quote_index=quote.revision)
    snapshot = {
        "items": [asdict(line) | {"id": str(line.id)} for line in quote.items],
        "subtotal_rial": quote.subtotal_rial,
    }
    draft.snapshot_ct = seal(owner, _location(draft), json.dumps(snapshot).encode())
    draft.save(force_insert=True)
    return draft.pk


def list_dates(client: Account) -> QuerySet[CatalogOrderDraft]:
    return _owned(client).only("id", "created_at").order_by("-created_at", "-pk")


def open_draft(client: Account, identity: UUID) -> dict[str, object]:
    draft = _owned(client).select_related("client").filter(pk=identity).first()
    if draft is None:
        raise NotFoundError
    grant = authorize(client, draft.client, Purpose.MARKETPLACE_ORDER, resource=identity)
    raw = unseal(grant, draft.client, _location(draft), bytes(draft.snapshot_ct))
    snapshot: dict[str, object] = json.loads(raw)
    return snapshot | {"id": draft.pk, "created_at": draft.created_at}


def remove(client: Account, identity: UUID) -> None:
    count, _ = _owned(client).filter(pk=identity).delete()
    if not count:
        raise NotFoundError


def forget(client: Account) -> None:
    CatalogOrderDraft.objects.filter(client=client).delete()
