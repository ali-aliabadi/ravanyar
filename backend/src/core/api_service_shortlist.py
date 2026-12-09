from datetime import date
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field

from core import service_shortlist
from core.api_marketplace import ListingRevision, ServiceOut
from core.auth import current

router = Router()


class Plan(Schema):
    quoted_rial: Annotated[int, Field(strict=True, ge=0, le=10**12)] | None = None
    follow_up_on: date | None = None


class ShortlistedService(Schema):
    id: UUID
    listing: ServiceOut | None
    status: service_shortlist.Progress
    plan: Plan | None = None


class FollowUp(ListingRevision):
    status: service_shortlist.Progress
    plan: Plan | None = None


@router.get("/me/service-shortlist", response=list[ShortlistedService], exclude_unset=True)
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
    plan: service_shortlist.FollowUpPlan | None = None
    if payload.plan is not None:
        follow_up_on = payload.plan.follow_up_on
        plan = {
            "quoted_rial": payload.plan.quoted_rial,
            "follow_up_on": follow_up_on.isoformat() if follow_up_on is not None else None,
        }
    service_shortlist.change_status(
        current(request).account, identity, payload.revision, payload.status, plan
    )
    return Status(204, None)
