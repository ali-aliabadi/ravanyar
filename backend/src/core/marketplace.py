"""An administrator-maintained catalog of public product information."""

import json
from dataclasses import asdict, dataclass, fields
from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Exists, OuterRef, QuerySet
from django.utils import timezone

from core.crypto import blind_index
from core.errors import AccessDeniedError, NotFoundError, WrongStateError
from core.models import (
    Account,
    CatalogProduct,
    CatalogSeller,
    ProductKind,
    ProviderListingReport,
    Role,
)
from core.models.catalog_product import SalePermissionBasis, ServiceMode, SponsorTopic
from core.verification import require_role

SERVICE_KINDS = (
    ProductKind.LEGAL,
    ProductKind.FINANCIAL,
    ProductKind.PRACTICE,
    ProductKind.FAMILY,
    ProductKind.INSURANCE,
    ProductKind.ROOM,
    ProductKind.OPPORTUNITY,
)
type ReviewSource = Literal["website", "registry"]
type ContactMode = Literal["online", "in_person"]


@dataclass(frozen=True)
class Details:
    title: str
    description: str
    seller_name: str
    kind: ProductKind
    price_rial: int | None
    sponsored: bool
    provider_url: str
    service_mode: ServiceMode
    service_area: str


def browse(
    kind: ProductKind | None,
    *,
    services: bool = False,
    sponsored: bool | None = None,
    sponsor_topic: SponsorTopic | None = None,
) -> QuerySet[CatalogProduct]:
    rows = CatalogProduct.objects.filter(published_at__isnull=False)
    rows = rows.filter(kind__in=SERVICE_KINDS) if services else rows.exclude(kind__in=SERVICE_KINDS)
    if kind is not None:
        rows = rows.filter(kind=kind)
    if sponsored is not None:
        rows = rows.filter(sponsored=sponsored)
    if sponsor_topic:
        rows = rows.filter(sponsored=True, sponsor_topic=sponsor_topic)
    return rows.order_by("-published_at", "-id")


def service_directory(
    kind: ProductKind | None, mode: ContactMode | None, *, area: str | None = None
) -> QuerySet[CatalogProduct]:
    rows = browse(kind, services=True)
    if area:
        rows = rows.filter(service_area=area)
    return rows if mode is None else rows.filter(service_mode__in=(mode, ServiceMode.BOTH))


def service_areas() -> list[str]:
    return list(
        browse(None, services=True)
        .exclude(service_area="")
        .order_by("service_area")
        .values_list("service_area", flat=True)
        .distinct()
    )


def drafts(admin: Account, *, reports_only: bool = False) -> QuerySet[CatalogProduct]:
    require_role(admin, Role.ADMIN)
    rows = CatalogProduct.objects.annotate(provider_report_count=Count("provider_reports"))
    if reports_only:
        rows = rows.filter(provider_report_count__gt=0)
    return rows.order_by("-created_at", "-id")


def _lock(identity: UUID) -> CatalogProduct:
    product = CatalogProduct.objects.select_for_update().filter(pk=identity).first()
    if product is None:
        raise NotFoundError
    return product


@transaction.atomic
def save(
    admin: Account,
    details: Details,
    identity: UUID | None = None,
    *,
    sponsor_topic: SponsorTopic | None = None,
) -> UUID:
    require_role(admin, Role.ADMIN)
    fields = asdict(details)
    if not details.sponsored or details.kind in SERVICE_KINDS:
        sponsor_topic = SponsorTopic.NONE
    if identity is None:
        return CatalogProduct.objects.create(**fields, sponsor_topic=sponsor_topic or "").pk
    product = _lock(identity)
    if product.published_at is not None:
        raise WrongStateError
    if any(getattr(product, name) != value for name, value in fields.items()):
        fields.update(
            provider_reviewed_at=None,
            provider_review_source="",
            provider_credential_checked_at=None,
            provider_credential_checked_by_id=None,
            quality_reviewed_at=None,
            sale_permission_reviewed_at=None,
            sale_permission_basis="",
            sale_permission_source="",
        )
        product.provider_reports.all().delete()
    if details.kind in SERVICE_KINDS:
        fields["seller_profile_id"] = None
    if sponsor_topic is not None:
        fields["sponsor_topic"] = sponsor_topic
    CatalogProduct.objects.filter(pk=identity).update(**fields)
    return product.pk


@transaction.atomic
def set_publication(admin: Account, identity: UUID, publish: bool) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    if (product.published_at is not None) != publish:
        product.published_at = timezone.now() if publish else None
        product.save(update_fields=["published_at"])


def _revision(product: CatalogProduct, scope: str) -> str:
    details = json.dumps([getattr(product, field.name) for field in fields(Details)])
    return blind_index(f"{scope}:{product.pk}:{details}")


def review_revision(product: CatalogProduct) -> str | None:
    if product.kind not in SERVICE_KINDS:
        return None
    return _revision(product, "service-listing-review")


def quality_review_revision(product: CatalogProduct) -> str | None:
    if product.kind in SERVICE_KINDS:
        return None
    scope = "catalog-quality-review"
    if product.seller_profile_id is not None:
        scope += f":{product.seller_profile_id}"
    return _revision(product, scope)


@transaction.atomic
def assign_seller(admin: Account, identity: UUID, seller: UUID | None) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    if product.kind in SERVICE_KINDS:
        raise NotFoundError
    if product.published_at is not None:
        raise WrongStateError
    if (
        seller is not None
        and not CatalogSeller.objects.filter(pk=seller, published_at__isnull=False).exists()
    ):
        raise NotFoundError
    if product.seller_profile_id != seller:
        CatalogProduct.objects.filter(pk=identity).update(
            seller_profile_id=seller,
            quality_reviewed_at=None,
            sale_permission_reviewed_at=None,
            sale_permission_basis="",
            sale_permission_source="",
        )


@transaction.atomic
def review_quality(admin: Account, identity: UUID, revision: str, reviewed: bool) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    current_revision = quality_review_revision(product)
    if current_revision is None:
        raise NotFoundError
    if current_revision != revision:
        raise WrongStateError
    if (product.quality_reviewed_at is not None) != reviewed:
        product.quality_reviewed_at = timezone.now() if reviewed else None
        product.save(update_fields=["quality_reviewed_at"])


@transaction.atomic
def review_sale_permission(
    admin: Account, identity: UUID, revision: str, basis: SalePermissionBasis | None, source: str
) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    current_revision = quality_review_revision(product)
    if current_revision is None:
        raise NotFoundError
    if current_revision != revision:
        raise WrongStateError
    if (product.sale_permission_basis, product.sale_permission_source) == (basis or "", source):
        return
    CatalogProduct.objects.filter(pk=identity).update(
        sale_permission_reviewed_at=timezone.now() if basis is not None else None,
        sale_permission_basis=basis or "",
        sale_permission_source=source,
    )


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


@transaction.atomic
def check_provider_credential(admin: Account, identity: UUID, revision: str, checked: bool) -> None:
    require_role(admin, Role.ADMIN)
    product = _lock(identity)
    current_revision = review_revision(product)
    if current_revision is None:
        raise NotFoundError
    if current_revision != revision:
        raise WrongStateError
    if (product.provider_credential_checked_at is not None) == checked:
        return
    product.provider_credential_checked_at = timezone.now() if checked else None
    product.provider_credential_checked_by = admin if checked else None
    product.save(update_fields=["provider_credential_checked_at", "provider_credential_checked_by"])


def _report_role(account: Account) -> None:
    if account.role not in (Role.CLIENT, Role.THERAPIST):
        raise AccessDeniedError


def report_state(actor: Account, identity: UUID) -> tuple[str, bool]:
    _report_role(actor)
    own = ProviderListingReport.objects.filter(listing_id=OuterRef("pk"), reporter=actor)
    listing = (
        browse(None, services=True)
        .filter(pk=identity)
        .annotate(flagged_by_actor=Exists(own))
        .first()
    )
    if listing is None:
        raise NotFoundError
    revision = review_revision(listing)
    if revision is None:
        raise NotFoundError
    flagged: bool = listing.flagged_by_actor
    return revision, flagged


@transaction.atomic
def set_report(actor: Account, identity: UUID, revision: str, flagged: bool) -> None:
    _report_role(actor)
    if (
        not Account.objects.select_for_update(no_key=True)
        .filter(pk=actor.pk, is_active=True)
        .exists()
    ):
        raise AccessDeniedError
    listing = _lock(identity)
    current_revision = review_revision(listing)
    if current_revision is None or listing.published_at is None:
        raise NotFoundError
    if current_revision != revision:
        raise WrongStateError
    if flagged:
        listing.provider_reports.get_or_create(reporter=actor)
    else:
        listing.provider_reports.filter(reporter=actor).delete()


@transaction.atomic
def clear_reports(admin: Account, identity: UUID, revision: str) -> None:
    require_role(admin, Role.ADMIN)
    listing = _lock(identity)
    current_revision = review_revision(listing)
    if current_revision is None:
        raise NotFoundError
    if current_revision != revision:
        raise WrongStateError
    listing.provider_reports.all().delete()


def forget(account: Account) -> None:
    ProviderListingReport.objects.filter(reporter=account).delete()
    CatalogProduct.objects.filter(provider_credential_checked_by=account).update(
        provider_credential_checked_by=None
    )
