from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.conf import settings
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, HttpUrl, StrictBool, StringConstraints, model_validator

from core import catalog_sellers, marketplace, marketplace_cart, marketplace_preferences
from core.auth import current
from core.models import CatalogProduct, CatalogSeller, ProductKind, SellerKind
from core.models.catalog_product import SalePermissionBasis, ServiceMode, SponsorTopic

router = Router()


class ProductIn(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)
    ]
    seller_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]
    kind: ProductKind
    price_rial: Annotated[int, Field(strict=True, ge=0, le=10**12)] | None = None
    sponsored: StrictBool = False


class ProductId(Schema):
    id: UUID


class SellerIn(Schema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)
    ]
    kind: SellerKind


class SellerOut(SellerIn):
    id: UUID


class DemoSellerActivity(Schema):
    order_count: int
    subtotal_rial: int


class SellerDraft(SellerOut):
    published_at: datetime | None
    published_product_count: int
    draft_product_count: int
    reviewed_product_count: int
    sponsored_product_count: int
    demo_activity: DemoSellerActivity | None = None

    @staticmethod
    def resolve_demo_activity(seller: CatalogSeller) -> DemoSellerActivity | None:
        if not settings.PRELAUNCH:
            return None
        return DemoSellerActivity(
            order_count=seller.demo_order_count, subtotal_rial=seller.demo_order_total_rial
        )


class CatalogIn(ProductIn):
    provider_url: HttpUrl | None = None
    service_mode: ServiceMode = ServiceMode.UNSPECIFIED
    service_area: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    sponsor_topic: SponsorTopic | None = None

    @model_validator(mode="after")
    def service_has_link(self) -> "CatalogIn":
        link = self.provider_url
        if self.sponsor_topic and (not self.sponsored or self.kind in marketplace.SERVICE_KINDS):
            raise ValueError("Choose a topic for a sponsored product.")
        if self.kind in marketplace.SERVICE_KINDS:
            if link is None or link.scheme != "https" or link.username or link.password:
                raise ValueError("Use a public HTTPS provider page without embedded credentials")
        elif link is not None or self.service_mode or self.service_area:
            raise ValueError("Contact details are available for service listings")
        return self


class ProductOut(ProductIn, ProductId):
    quality_reviewed_at: datetime | None
    seller_profile_id: UUID | None

    @staticmethod
    def resolve_seller_profile_id(product: CatalogProduct) -> UUID | None:
        profile = product.seller_profile
        return profile.pk if profile is not None and profile.published_at is not None else None


class ServiceOut(ProductIn, ProductId):
    provider_url: str
    service_mode: ServiceMode
    service_area: str
    provider_reviewed_at: datetime | None
    provider_credential_checked_at: datetime | None
    provider_listing_revision: str | None

    @staticmethod
    def resolve_provider_listing_revision(product: CatalogProduct) -> str | None:
        return marketplace.review_revision(product)


class AdminProduct(ServiceOut):
    published_at: datetime | None
    provider_review_source: str
    provider_review_revision: str | None
    provider_report_count: int
    quality_reviewed_at: datetime | None
    quality_review_revision: str | None
    seller_profile_id: UUID | None
    sponsor_topic: SponsorTopic
    sale_permission_reviewed_at: datetime | None
    sale_permission_basis: str
    sale_permission_source: str

    resolve_provider_review_revision = staticmethod(marketplace.review_revision)
    resolve_quality_review_revision = staticmethod(marketplace.quality_review_revision)


class ListingRevision(Schema):
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class ProviderReviewIn(ListingRevision):
    source: marketplace.ReviewSource | None


class ProviderCredentialCheckIn(ListingRevision):
    checked: StrictBool


class QualityReviewIn(ListingRevision):
    reviewed: StrictBool


class SalePermissionIn(ListingRevision):
    basis: SalePermissionBasis | None
    source: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_source(self) -> "SalePermissionIn":
        if (self.basis is None) != (self.source is None):
            raise ValueError("Provide both a sale permission basis and a public source.")
        if self.source and (
            self.source.scheme != "https"
            or self.source.username
            or self.source.password
            or len(str(self.source)) > 2048
        ):
            raise ValueError("Use a public HTTPS source without embedded credentials.")
        return self


class ReportState(ListingRevision):
    flagged: StrictBool


class CartQuantity(Schema):
    quantity: Annotated[int, Field(strict=True, ge=1, le=9)] | None = None


class SponsoredPreference(Schema):
    sponsor_topic: SponsorTopic


class CartItem(Schema):
    id: UUID
    quantity: int
    title: str | None
    price_rial: int | None


class CartQuoteLine(CartItem):
    line_total_rial: int | None


class CartQuote(Schema):
    items: list[CartQuoteLine]
    subtotal_rial: int | None
    revision: str | None


@router.get("/me/marketplace-cart", response=list[CartItem])
def cart(request: HttpRequest, response: HttpResponse) -> list[marketplace_cart.Item]:
    response["Cache-Control"] = "no-store"
    return marketplace_cart.items(current(request).account)


@router.get("/me/marketplace-cart/quote", response=CartQuote)
def cart_quote(request: HttpRequest, response: HttpResponse) -> marketplace_cart.Quote:
    response["Cache-Control"] = "no-store"
    return marketplace_cart.quote(current(request).account)


@router.put("/me/marketplace-cart/{identity}", response={204: None})
def set_cart_item(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: CartQuantity
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_cart.set_item(current(request).account, identity, payload.quantity)
    return Status(204, None)


@router.delete("/me/marketplace-cart/{identity}", response={204: None})
def remove_cart_item(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_cart.remove_item(current(request).account, identity)
    return Status(204, None)


@router.get("/me/marketplace-sponsored-topic", response=SponsoredPreference)
def sponsored_preference(request: HttpRequest, response: HttpResponse) -> SponsoredPreference:
    response["Cache-Control"] = "no-store"
    return SponsoredPreference(
        sponsor_topic=marketplace_preferences.read_topic(current(request).account)
    )


@router.put("/me/marketplace-sponsored-topic", response={204: None})
def save_sponsored_preference(
    request: HttpRequest, response: HttpResponse, payload: SponsoredPreference
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    marketplace_preferences.save_topic(current(request).account, payload.sponsor_topic)
    return Status(204, None)


@router.get("/marketplace", response=list[ProductOut])
@paginate(PageNumberPagination, page_size=20)
def browse(
    request: HttpRequest,
    kind: ProductKind | None = None,
    seller: UUID | None = None,
    sponsored: bool | None = None,
    sponsor_topic: SponsorTopic | None = None,
) -> QuerySet[CatalogProduct]:
    rows = marketplace.browse(kind, sponsored=sponsored, sponsor_topic=sponsor_topic)
    rows = rows.select_related("seller_profile")
    if seller is not None:
        rows = rows.filter(seller_profile_id=seller, seller_profile__published_at__isnull=False)
    return rows


@router.get("/professional-services", response=list[ServiceOut])
@paginate(PageNumberPagination, page_size=20)
def directory(
    request: HttpRequest,
    response: HttpResponse,
    kind: ProductKind | None = None,
    mode: marketplace.ContactMode | None = None,
    area: Annotated[str, StringConstraints(max_length=100)] | None = None,
) -> QuerySet[CatalogProduct]:
    response["Cache-Control"] = "no-store"
    return marketplace.service_directory(kind, mode, area=area)


@router.get("/professional-services/areas", response=list[str])
def service_areas(request: HttpRequest) -> list[str]:
    return marketplace.service_areas()


@router.get("/professional-services/{identity}/report", response=ReportState)
def provider_report(request: HttpRequest, response: HttpResponse, identity: UUID) -> ReportState:
    response["Cache-Control"] = "no-store"
    revision, flagged = marketplace.report_state(current(request).account, identity)
    return ReportState(revision=revision, flagged=flagged)


@router.put("/professional-services/{identity}/report", response={204: None})
def flag_provider(request: HttpRequest, identity: UUID, payload: ReportState) -> Status[None]:
    marketplace.set_report(current(request).account, identity, payload.revision, payload.flagged)
    return Status(204, None)


@router.get("/admin/marketplace", response=list[AdminProduct])
@paginate(PageNumberPagination, page_size=20)
def catalog(
    request: HttpRequest,
    response: HttpResponse,
    reports_only: bool = False,
) -> QuerySet[CatalogProduct]:
    response["Cache-Control"] = "no-store"
    return marketplace.drafts(current(request).account, reports_only=reports_only)


def _details(payload: CatalogIn) -> marketplace.Details:
    return marketplace.Details(
        **payload.model_dump(exclude={"provider_url", "sponsor_topic"}),
        provider_url=str(payload.provider_url or ""),
    )


@router.post("/admin/marketplace", response={201: ProductId})
def create(request: HttpRequest, payload: CatalogIn) -> Status[ProductId]:
    identity = marketplace.save(
        current(request).account, _details(payload), sponsor_topic=payload.sponsor_topic
    )
    return Status(201, ProductId(id=identity))


@router.get("/marketplace/sellers", response=list[SellerOut])
@paginate(PageNumberPagination, page_size=20)
def sellers(request: HttpRequest, kind: SellerKind | None = None) -> QuerySet[CatalogSeller]:
    return catalog_sellers.published(kind)


@router.get("/marketplace/sellers/{identity}", response=SellerOut)
def seller_profile(request: HttpRequest, identity: UUID) -> CatalogSeller:
    return catalog_sellers.profile(identity)


@router.get("/admin/marketplace/sellers", response=list[SellerDraft], exclude_defaults=True)
@paginate(PageNumberPagination, page_size=20)
def seller_drafts(request: HttpRequest, response: HttpResponse) -> QuerySet[CatalogSeller]:
    response["Cache-Control"] = "no-store"
    return catalog_sellers.administration(current(request).account)


@router.get(
    "/admin/marketplace/sellers/{identity}/demo-commission",
    response=catalog_sellers.CommissionPreview,
)
def demo_commission(
    request: HttpRequest,
    response: HttpResponse,
    identity: UUID,
    basis_points: Annotated[int, Field(ge=0, le=10000)],
) -> catalog_sellers.CommissionPreview:
    response["Cache-Control"] = "no-store"
    return catalog_sellers.demo_commission(current(request).account, identity, basis_points)


@router.post("/admin/marketplace/sellers", response={201: SellerOut})
def create_seller(request: HttpRequest, payload: SellerIn) -> Status[SellerOut]:
    identity = catalog_sellers.save(
        current(request).account, catalog_sellers.Details(**payload.model_dump())
    )
    return Status(201, SellerOut(id=identity, **payload.model_dump()))


@router.put("/admin/marketplace/sellers/{identity}", response={204: None})
def edit_seller(request: HttpRequest, identity: UUID, payload: SellerIn) -> Status[None]:
    catalog_sellers.save(
        current(request).account, catalog_sellers.Details(**payload.model_dump()), identity
    )
    return Status(204, None)


@router.post("/admin/marketplace/sellers/{identity}/publish", response={204: None})
def publish_seller(request: HttpRequest, identity: UUID) -> Status[None]:
    catalog_sellers.set_publication(current(request).account, identity, True)
    return Status(204, None)


@router.delete("/admin/marketplace/sellers/{identity}/publish", response={204: None})
def withdraw_seller(request: HttpRequest, identity: UUID) -> Status[None]:
    catalog_sellers.set_publication(current(request).account, identity, False)
    return Status(204, None)


@router.put("/admin/marketplace/{identity}", response={204: None})
def edit(request: HttpRequest, identity: UUID, payload: CatalogIn) -> Status[None]:
    marketplace.save(
        current(request).account, _details(payload), identity, sponsor_topic=payload.sponsor_topic
    )
    return Status(204, None)


@router.post("/admin/marketplace/{identity}/publish", response={204: None})
def publish(request: HttpRequest, identity: UUID) -> Status[None]:
    marketplace.set_publication(current(request).account, identity, True)
    return Status(204, None)


@router.delete("/admin/marketplace/{identity}/publish", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    marketplace.set_publication(current(request).account, identity, False)
    return Status(204, None)


@router.put("/admin/marketplace/{identity}/provider-review", response={204: None})
def review_provider(
    request: HttpRequest, identity: UUID, payload: ProviderReviewIn
) -> Status[None]:
    marketplace.review(current(request).account, identity, payload.revision, payload.source)
    return Status(204, None)


@router.put("/admin/marketplace/{identity}/quality-review", response={204: None})
def review_quality(request: HttpRequest, identity: UUID, payload: QualityReviewIn) -> Status[None]:
    marketplace.review_quality(
        current(request).account, identity, payload.revision, payload.reviewed
    )
    return Status(204, None)


@router.put("/admin/marketplace/{identity}/sale-permission", response={204: None})
def review_sale_permission(
    request: HttpRequest, identity: UUID, payload: SalePermissionIn
) -> Status[None]:
    marketplace.review_sale_permission(
        current(request).account,
        identity,
        payload.revision,
        payload.basis,
        str(payload.source or ""),
    )
    return Status(204, None)


@router.put("/admin/marketplace/{identity}/provider-credential-check", response={204: None})
def check_provider_credential(
    request: HttpRequest, identity: UUID, payload: ProviderCredentialCheckIn
) -> Status[None]:
    marketplace.check_provider_credential(
        current(request).account, identity, payload.revision, payload.checked
    )
    return Status(204, None)


class SellerAssignment(Schema):
    seller_profile_id: UUID | None


@router.put("/admin/marketplace/{identity}/seller", response={204: None})
def set_seller(request: HttpRequest, identity: UUID, payload: SellerAssignment) -> Status[None]:
    marketplace.assign_seller(current(request).account, identity, payload.seller_profile_id)
    return Status(204, None)


@router.delete("/admin/marketplace/{identity}/provider-reports", response={204: None})
def resolve_provider_reports(
    request: HttpRequest, identity: UUID, payload: ListingRevision
) -> Status[None]:
    marketplace.clear_reports(current(request).account, identity, payload.revision)
    return Status(204, None)
