from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StringConstraints

from core import referrals
from core.auth import current
from core.models import ReferralStatus

router = Router()
Page = Annotated[int, Field(ge=1)]


class Proposal(Schema):
    booking_id: UUID
    recipient_id: UUID
    consultation_question: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
        | None
    ) = None


class ReferralId(Schema):
    id: UUID


class ReferralEntry(ReferralId):
    appointment_at: datetime
    expires_at: datetime
    sender: str
    recipient: str
    status: ReferralStatus
    received: bool
    accepted_at: datetime | None


class ReferralDetail(ReferralEntry):
    summary: str | None
    consultation_question: str | None
    consent_version: str | None


class ReferralPage(Schema):
    items: list[ReferralEntry]
    count: int


class Approval(Schema):
    version: Annotated[str, StringConstraints(max_length=32)]


class ResponseIn(Schema):
    decision: referrals.Decision


@router.get("/me/referrals", response=ReferralPage)
def entries(request: HttpRequest, response: HttpResponse, page: Page = 1) -> ReferralPage:
    response["Cache-Control"] = "no-store"
    items, count = referrals.page(current(request).account, page)
    return ReferralPage(items=[ReferralEntry.model_validate(item) for item in items], count=count)


@router.post("/me/referrals", response={201: ReferralId})
def propose(request: HttpRequest, response: HttpResponse, payload: Proposal) -> Status[ReferralId]:
    response["Cache-Control"] = "no-store"
    referral = referrals.propose(
        current(request).account,
        payload.booking_id,
        payload.recipient_id,
        payload.consultation_question,
    )
    return Status(201, ReferralId(id=referral))


@router.get("/me/referrals/{identity}", response=ReferralDetail)
def detail(request: HttpRequest, response: HttpResponse, identity: UUID) -> ReferralDetail:
    response["Cache-Control"] = "no-store"
    item = referrals.detail(current(request).account, identity)
    return ReferralDetail(
        **ReferralEntry.model_validate(item.entry).model_dump(),
        summary=item.summary,
        consultation_question=item.consultation_question,
        consent_version=item.consent_version,
    )


@router.put("/me/referrals/{identity}/consent", response={204: None})
def approve(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: Approval
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    referrals.approve(current(request).account, identity, payload.version)
    return Status(204, None)


@router.delete("/me/referrals/{identity}/consent", response={204: None})
def withdraw(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    referrals.withdraw(current(request).account, identity)
    return Status(204, None)


@router.put("/me/referrals/{identity}/response", response={204: None})
def respond(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: ResponseIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    referrals.respond(current(request).account, identity, payload.decision)
    return Status(204, None)
