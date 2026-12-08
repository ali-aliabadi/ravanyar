from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, HttpUrl, StrictBool, StringConstraints, model_validator

from core import marketplace
from core.auth import current
from core.models import CatalogProduct, ProductKind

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


class CatalogIn(ProductIn):
    provider_url: HttpUrl | None = None

    @model_validator(mode="after")
    def service_has_link(self) -> "CatalogIn":
        link = self.provider_url
        if self.kind in marketplace.SERVICE_KINDS:
            if link is None or link.scheme != "https" or link.username or link.password:
                raise ValueError("Use a public HTTPS provider page without embedded credentials")
        elif link is not None:
            raise ValueError("Provider links are available for service listings")
        return self


class ProductOut(ProductIn, ProductId):
    pass


class ServiceOut(ProductOut):
    provider_url: str
    provider_reviewed_at: datetime | None


class AdminProduct(ServiceOut):
    published_at: datetime | None
    provider_review_source: str
    provider_review_revision: str | None

    @staticmethod
    def resolve_provider_review_revision(product: CatalogProduct) -> str | None:
        return marketplace.review_revision(product)


class ProviderReviewIn(Schema):
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    source: marketplace.ReviewSource | None


@router.get("/marketplace", response=list[ProductOut])
@paginate(PageNumberPagination, page_size=20)
def browse(request: HttpRequest, kind: ProductKind | None = None) -> QuerySet[CatalogProduct]:
    return marketplace.browse(kind)


@router.get("/professional-services", response=list[ServiceOut])
@paginate(PageNumberPagination, page_size=20)
def directory(request: HttpRequest, kind: ProductKind | None = None) -> QuerySet[CatalogProduct]:
    return marketplace.browse(kind, services=True)


@router.get("/admin/marketplace", response=list[AdminProduct])
@paginate(PageNumberPagination, page_size=20)
def catalog(request: HttpRequest, response: HttpResponse) -> QuerySet[CatalogProduct]:
    response["Cache-Control"] = "no-store"
    return marketplace.drafts(current(request).account)


def _details(payload: CatalogIn) -> marketplace.Details:
    return marketplace.Details(
        **payload.model_dump(exclude={"provider_url"}), provider_url=str(payload.provider_url or "")
    )


@router.post("/admin/marketplace", response={201: ProductId})
def create(request: HttpRequest, payload: CatalogIn) -> Status[ProductId]:
    identity = marketplace.save(current(request).account, _details(payload))
    return Status(201, ProductId(id=identity))


@router.put("/admin/marketplace/{identity}", response={204: None})
def edit(request: HttpRequest, identity: UUID, payload: CatalogIn) -> Status[None]:
    marketplace.save(current(request).account, _details(payload), identity)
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
