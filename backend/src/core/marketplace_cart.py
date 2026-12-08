"""An encrypted, account-owned shopping cart for the public product catalog."""

import json
from dataclasses import dataclass
from uuid import UUID

from django.db import transaction

from core import marketplace
from core.access import authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Purpose, Role
from core.verification import require_role

MAX_PRODUCTS = 20


@dataclass(frozen=True)
class Item:
    id: UUID
    quantity: int
    title: str | None
    price_rial: int | None


@dataclass(frozen=True)
class QuoteLine(Item):
    line_total_rial: int | None


@dataclass(frozen=True)
class Quote:
    items: list[QuoteLine]
    subtotal_rial: int | None
    revision: str | None


def _location(client: Account) -> bytes:
    return aad("core_account", "marketplace_cart", client.pk)


def _saved(client: Account) -> dict[str, int]:
    if client.marketplace_cart_ct is None:
        return {}
    grant = authorize(client, client, Purpose.MARKETPLACE_CART)
    raw = unseal(grant, client, _location(client), bytes(client.marketplace_cart_ct))
    values: dict[str, int] = json.loads(raw)
    return values


def _owner(client: Account, *, lock: bool = False) -> Account:
    require_role(client, Role.CLIENT)
    rows = Account.objects.filter(pk=client.pk, role=Role.CLIENT, is_active=True)
    owner = (rows.select_for_update() if lock else rows).first()
    if owner is None:
        raise NotFoundError
    return owner


def items(client: Account) -> list[Item]:
    saved = _saved(_owner(client))
    products = marketplace.browse(None).only("id", "title", "price_rial").in_bulk(saved)
    rows = []
    for key, quantity in saved.items():
        identity = UUID(key)
        product = products.get(identity)
        rows.append(
            Item(
                identity,
                quantity,
                product.title if product else None,
                product.price_rial if product else None,
            )
        )
    return rows


def quote(client: Account) -> Quote:
    lines = [
        QuoteLine(
            item.id,
            item.quantity,
            item.title,
            item.price_rial,
            item.price_rial * item.quantity if item.price_rial is not None else None,
        )
        for item in items(client)
    ]
    if not lines or any(line.line_total_rial is None for line in lines):
        return Quote(lines, None, None)
    subtotal = sum(line.line_total_rial or 0 for line in lines)
    exact = [(str(line.id), line.title, line.quantity, line.price_rial) for line in lines]
    revision = blind_index(f"marketplace-cart-quote:{client.pk}:{json.dumps(sorted(exact))}")
    return Quote(lines, subtotal, revision)


def _store(client: Account, saved: dict[str, int]) -> None:
    client.marketplace_cart_ct = (
        seal(client, _location(client), json.dumps(saved).encode()) if saved else None
    )
    client.save(update_fields=["marketplace_cart_ct"])


@transaction.atomic
def set_item(client: Account, identity: UUID, quantity: int | None) -> None:
    owner = _owner(client, lock=True)
    if not marketplace.browse(None).filter(pk=identity).exists():
        raise NotFoundError
    saved = _saved(owner)
    key = str(identity)
    if key not in saved and len(saved) >= MAX_PRODUCTS:
        raise WrongStateError
    requested = quantity if quantity is not None else saved.get(key, 1)
    if saved.get(key) != requested:
        saved[key] = requested
        _store(owner, saved)


@transaction.atomic
def remove_item(client: Account, identity: UUID) -> None:
    owner = _owner(client, lock=True)
    saved = _saved(owner)
    if saved.pop(str(identity), None) is not None:
        _store(owner, saved)
