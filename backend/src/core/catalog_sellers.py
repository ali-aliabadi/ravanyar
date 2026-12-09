"""Published business profiles managed by marketplace administrators."""

from dataclasses import dataclass
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.demo_revenue import split_test_subtotal
from core.errors import NotFoundError, WrongStateError
from core.models import Account, CatalogSeller, Role, SellerKind
from core.verification import require_role


@dataclass(frozen=True)
class Details:
    name: str
    description: str
    kind: SellerKind


@dataclass(frozen=True)
class CommissionPreview:
    subtotal_rial: str
    platform_rial: str
    seller_rial: str


def demo_commission(admin: Account, identity: UUID, basis_points: int) -> CommissionPreview:
    require_role(admin, Role.ADMIN)
    if not settings.PRELAUNCH:
        raise NotFoundError
    subtotal = (
        CatalogSeller.objects.filter(pk=identity)
        .values_list("demo_order_total_rial", flat=True)
        .first()
    )
    if subtotal is None:
        raise NotFoundError
    platform, seller = split_test_subtotal(subtotal, basis_points)
    return CommissionPreview(str(subtotal), str(platform), str(seller))


def published(kind: SellerKind | None = None) -> QuerySet[CatalogSeller]:
    rows = CatalogSeller.objects.filter(published_at__isnull=False)
    if kind is not None:
        rows = rows.filter(kind=kind)
    return rows.order_by("name", "pk")


def profile(identity: UUID) -> CatalogSeller:
    seller = published().filter(pk=identity).first()
    if seller is None:
        raise NotFoundError
    return seller


def administration(admin: Account) -> QuerySet[CatalogSeller]:
    require_role(admin, Role.ADMIN)
    live = Q(catalogproduct__published_at__isnull=False)
    return CatalogSeller.objects.annotate(
        published_product_count=Count("catalogproduct", filter=live),
        draft_product_count=Count("catalogproduct", filter=~live),
        reviewed_product_count=Count(
            "catalogproduct", filter=live & Q(catalogproduct__quality_reviewed_at__isnull=False)
        ),
        sponsored_product_count=Count(
            "catalogproduct", filter=live & Q(catalogproduct__sponsored=True)
        ),
    ).order_by("-created_at", "-pk")


def _lock(identity: UUID) -> CatalogSeller:
    seller = CatalogSeller.objects.select_for_update().filter(pk=identity).first()
    if seller is None:
        raise NotFoundError
    return seller


@transaction.atomic
def save(admin: Account, details: Details, identity: UUID | None = None) -> UUID:
    require_role(admin, Role.ADMIN)
    if identity is None:
        return CatalogSeller.objects.create(
            name=details.name, description=details.description, kind=details.kind
        ).pk
    seller = _lock(identity)
    if seller.published_at is not None:
        raise WrongStateError
    seller.name, seller.description, seller.kind = details.name, details.description, details.kind
    seller.save(update_fields=["name", "description", "kind"])
    return seller.pk


@transaction.atomic
def set_publication(admin: Account, identity: UUID, publish: bool) -> None:
    require_role(admin, Role.ADMIN)
    seller = _lock(identity)
    if (seller.published_at is not None) != publish:
        seller.published_at = timezone.now() if publish else None
        seller.save(update_fields=["published_at"])
