from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, StrictBool, StringConstraints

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


class ProductOut(ProductIn, ProductId):
    pass


class AdminProduct(ProductOut):
    published_at: datetime | None


@router.get("/marketplace", response=list[ProductOut])
@paginate(PageNumberPagination, page_size=20)
def browse(request: HttpRequest, kind: ProductKind | None = None) -> QuerySet[CatalogProduct]:
    return marketplace.browse(kind)


@router.get("/admin/marketplace", response=list[AdminProduct])
@paginate(PageNumberPagination, page_size=20)
def catalog(request: HttpRequest, response: HttpResponse) -> QuerySet[CatalogProduct]:
    response["Cache-Control"] = "no-store"
    return marketplace.drafts(current(request).account)


@router.post("/admin/marketplace", response={201: ProductId})
def create(request: HttpRequest, payload: ProductIn) -> Status[ProductId]:
    identity = marketplace.save(
        current(request).account, marketplace.Details(**payload.model_dump())
    )
    return Status(201, ProductId(id=identity))


@router.put("/admin/marketplace/{identity}", response={204: None})
def edit(request: HttpRequest, identity: UUID, payload: ProductIn) -> Status[None]:
    marketplace.save(
        current(request).account, marketplace.Details(**payload.model_dump()), identity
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
