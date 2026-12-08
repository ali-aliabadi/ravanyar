from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status

from core import service_shortlist
from core.api_marketplace import ListingRevision, ServiceOut
from core.auth import current

router = Router()


class ShortlistedService(Schema):
    id: UUID
    listing: ServiceOut | None
    status: service_shortlist.Progress


class FollowUp(ListingRevision):
    status: service_shortlist.Progress


@router.get("/me/service-shortlist", response=list[ShortlistedService])
def shortlist(request: HttpRequest, response: HttpResponse) -> list[service_shortlist.Entry]:
    response["Cache-Control"] = "no-store"
    return service_shortlist.entries(current(request).account)


@router.put("/me/service-shortlist/{identity}", response={204: None})
def save(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: ListingRevision
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    service_shortlist.save(current(request).account, identity, payload.revision)
    return Status(204, None)


@router.delete("/me/service-shortlist/{identity}", response={204: None})
def remove(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    service_shortlist.remove(current(request).account, identity)
    return Status(204, None)


@router.put("/me/service-shortlist/{identity}/status", response={204: None})
def set_status(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: FollowUp
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    service_shortlist.change_status(
        current(request).account, identity, payload.revision, payload.status
    )
    return Status(204, None)
