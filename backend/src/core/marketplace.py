"""An administrator-maintained catalog of public product information."""

import json
from dataclasses import asdict, dataclass, fields
from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.crypto import blind_index
from core.errors import NotFoundError, WrongStateError
from core.models import Account, CatalogProduct, ProductKind, Role
from core.verification import require_role

SERVICE_KINDS = (ProductKind.LEGAL, ProductKind.FINANCIAL, ProductKind.PRACTICE, ProductKind.FAMILY)
type ReviewSource = Literal["website", "registry"]


@dataclass(frozen=True)
class Details:
    title: str
    description: str
    seller_name: str
    kind: ProductKind
    price_rial: int | None
    sponsored: bool
    provider_url: str


def browse(kind: ProductKind | None, *, services: bool = False) -> QuerySet[CatalogProduct]:
    rows = CatalogProduct.objects.filter(published_at__isnull=False)
    rows = rows.filter(kind__in=SERVICE_KINDS) if services else rows.exclude(kind__in=SERVICE_KINDS)
    if kind is not None:
        rows = rows.filter(kind=kind)
    return rows.order_by("-published_at", "-id")


def drafts(admin: Account) -> QuerySet[CatalogProduct]:
    require_role(admin, Role.ADMIN)
    return CatalogProduct.objects.order_by("-created_at", "-id")


def _lock(identity: UUID) -> CatalogProduct:
    product = CatalogProduct.objects.select_for_update().filter(pk=identity).first()
    if product is None:
        raise NotFoundError
    return product


@transaction.atomic
def save(admin: Account, details: Details, identity: UUID | None = None) -> UUID:
    require_role(admin, Role.ADMIN)
    fields = asdict(details)
    if identity is None:
        return CatalogProduct.objects.create(**fields).pk
    product = _lock(identity)
    if product.published_at is not None:
        raise WrongStateError
    if any(getattr(product, name) != value for name, value in fields.items()):
        fields.update(provider_reviewed_at=None, provider_review_source="")
    CatalogProduct.objects.filter(pk=identity).update(**fields)
    return product.pk


@transaction.atomic
def set_publication(admin: Account, identity: UUID, publish: bool) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    if (product.published_at is not None) != publish:
        product.published_at = timezone.now() if publish else None
        product.save(update_fields=["published_at"])


def review_revision(product: CatalogProduct) -> str | None:
    if product.kind not in SERVICE_KINDS:
        return None
    details = json.dumps([getattr(product, field.name) for field in fields(Details)])
    return blind_index(f"service-listing-review:{product.pk}:{details}")


@transaction.atomic
def review(admin: Account, identity: UUID, revision: str, source: ReviewSource | None) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    current_revision = review_revision(product)
    if current_revision is None:
        raise NotFoundError
    if current_revision != revision:
        raise WrongStateError
    product.provider_reviewed_at = timezone.now() if source is not None else None
    product.provider_review_source = source or ""
    product.save(update_fields=["provider_reviewed_at", "provider_review_source"])
