"""Private immutable draft snapshots of verified marketplace carts."""

import hmac
import json
from collections.abc import Mapping
from dataclasses import asdict
from typing import TypedDict
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import marketplace, marketplace_cart, zarinpal
from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError, WrongStateError
from core.models import (
    Account,
    CatalogOrderDraft,
    CatalogOrderSandboxPayment,
    OrderPaymentStatus,
    Purpose,
    Role,
)
from core.verification import require_role


class DraftLine(TypedDict):
    id: str
    title: str
    quantity: int
    price_rial: int
    line_total_rial: int


class DraftSnapshot(TypedDict):
    items: list[DraftLine]
    subtotal_rial: int


def snapshot_location(draft: CatalogOrderDraft) -> bytes:
    return aad("core_catalogorderdraft", "snapshot", draft.pk)


def demo_enabled(client: Account) -> bool:
    return (
        settings.PRELAUNCH
        and zarinpal.marketplace_mode() is None
        and any(client.phone_index == blind_index(phone) for phone in settings.TEST_PHONES)
    )


def _owned(client: Account) -> QuerySet[CatalogOrderDraft]:
    require_role(client, Role.CLIENT)
    return CatalogOrderDraft.objects.filter(client=client, client__is_active=True)


def lock_owner(client: Account) -> Account:
    require_role(client, Role.CLIENT)
    owner = (
        Account.objects.select_for_update()
        .filter(pk=client.pk, role=Role.CLIENT, is_active=True)
        .first()
    )
    if owner is None:
        raise NotFoundError
    return owner


def _save_draft(owner: Account, quote_index: str, contents: Mapping[str, object]) -> UUID:
    draft = CatalogOrderDraft(client=owner, quote_index=quote_index)
    draft.snapshot_ct = seal(owner, snapshot_location(draft), json.dumps(contents).encode())
    draft.save(force_insert=True)
    return draft.pk


@transaction.atomic
def create(client: Account, revision: str) -> UUID:
    owner = lock_owner(client)
    existing = _owned(owner).filter(quote_index=revision).values_list("pk", flat=True).first()
    if existing is not None:
        return existing
    quote = marketplace_cart.quote(owner)
    if quote.revision is None or not hmac.compare_digest(quote.revision, revision):
        raise WrongStateError
    contents = {
        "items": [asdict(line) | {"id": str(line.id)} for line in quote.items],
        "subtotal_rial": quote.subtotal_rial,
    }
    return _save_draft(owner, quote.revision, contents)


def list_dates(client: Account) -> QuerySet[CatalogOrderDraft]:
    return _owned(client).only("id", "created_at").order_by("-created_at", "-pk")


def owned_draft(client: Account, identity: UUID) -> CatalogOrderDraft:
    draft = _owned(client).select_related("client").filter(pk=identity).first()
    if draft is None:
        raise NotFoundError
    return draft


def snapshot(client: Account, draft: CatalogOrderDraft) -> DraftSnapshot:
    grant = authorize(client, draft.client, Purpose.MARKETPLACE_ORDER, resource=draft.pk)
    raw = unseal(grant, draft.client, snapshot_location(draft), bytes(draft.snapshot_ct))
    contents: DraftSnapshot = json.loads(raw)
    return contents


def offer_current(contents: DraftSnapshot) -> bool:
    quoted = {row["id"]: (row["title"], row["price_rial"]) for row in contents["items"]}
    product_rows = (
        marketplace.browse(None)
        .filter(pk__in=quoted)
        .order_by("pk")
        .select_for_update(no_key=True)
        .only("id", "title", "price_rial")
    )
    return {str(row.pk): (row.title, row.price_rial) for row in product_rows} == quoted


@transaction.atomic
def repeat(client: Account, identity: UUID) -> UUID:
    owner = lock_owner(client)
    source = owned_draft(owner, identity)
    if not CatalogOrderSandboxPayment.objects.filter(
        draft=source, status=OrderPaymentStatus.VERIFIED
    ).exists():
        raise WrongStateError
    revision = blind_index(f"marketplace-repeat-order:{owner.pk}:{source.pk}")
    existing = _owned(owner).filter(quote_index=revision).values_list("pk", flat=True).first()
    if existing is not None:
        return existing
    contents = snapshot(owner, source)
    if not offer_current(contents):
        raise WrongStateError
    return _save_draft(owner, revision, contents)


def open_draft(client: Account, identity: UUID) -> dict[str, object]:
    draft = owned_draft(client, identity)
    payment = CatalogOrderSandboxPayment.objects.filter(draft=draft).first()
    can_start = (
        payment is None
        or payment.status == OrderPaymentStatus.FAILED
        or (
            payment.status == OrderPaymentStatus.PENDING
            and (payment.expires_at > timezone.now() or payment.authority_ct is None)
        )
    )
    payment_mode = zarinpal.Mode(payment.gateway_mode) if payment is not None else None
    can_start_live = (
        can_start
        and zarinpal.marketplace_mode() == zarinpal.Mode.LIVE
        and (
            payment is None
            or (
                payment_mode == zarinpal.Mode.LIVE
                and zarinpal.can_verify(payment_mode, payment.gateway_account_index)
            )
        )
    )
    return {
        **snapshot(client, draft),
        "id": draft.pk,
        "created_at": draft.created_at,
        "sandbox_payment_id": payment.pk
        if payment is not None and payment_mode == zarinpal.Mode.SANDBOX
        else None,
        "sandbox_can_start": can_start and payment_mode != zarinpal.Mode.LIVE,
        "live_payment_id": payment.pk
        if payment is not None and payment_mode == zarinpal.Mode.LIVE
        else None,
        "live_can_start": can_start_live,
        "can_repeat": payment is not None and payment.status == OrderPaymentStatus.VERIFIED,
        "demo_can_create": payment is None and demo_enabled(client),
        "can_delete": payment is None or payment.status == OrderPaymentStatus.FAILED,
    }


@transaction.atomic
def remove(client: Account, identity: UUID) -> None:
    owner = lock_owner(client)
    draft = owned_draft(owner, identity)
    if (
        CatalogOrderSandboxPayment.objects.filter(draft=draft)
        .exclude(status=OrderPaymentStatus.FAILED)
        .exists()
    ):
        raise WrongStateError
    draft.delete()


def forget(client: Account) -> None:
    CatalogOrderDraft.objects.filter(client=client).delete()
