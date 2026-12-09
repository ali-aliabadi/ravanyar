from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StringConstraints

from core import opinions, referral_goals, referrals
from core.auth import current
from core.models import ReferralStatus

router = Router()
Page = Annotated[int, Field(ge=1)]


class RecipientChoice(Schema):
    recipient_id: UUID
    consultation_question: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
        | None
    ) = None


class Proposal(RecipientChoice):
    booking_id: UUID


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
    review_completed_at: datetime | None = None


class ReferralDetail(ReferralEntry):
    summary: str | None
    consultation_question: str | None
    consent_version: str | None
    question_only_version: str | None
    written_opinion_shared: bool
    alternative_excluded_recipient: UUID | None
    unanswered_expiry: bool


class ReferralPage(Schema):
    items: list[ReferralEntry]
    count: int


class Approval(Schema):
    version: Annotated[str, StringConstraints(max_length=32)]


class ReferralApproval(Approval):
    days: Annotated[int, Field(strict=True, ge=1, le=referrals.DURATION.days)] = (
        referrals.DURATION.days
    )


class ResponseIn(Schema):
    decision: referrals.Decision


class GoalsApproval(Approval):
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class ReferralGoals(Schema):
    shared: str | None
    shared_at: datetime | None
    preview: str | None
    revision: str | None
    version: str | None


class OpinionOut(Schema):
    consent_version: str
    permitted: bool
    can_publish: bool
    published_at: datetime | None
    text: str | None
    share_version: str | None
    shared: bool


class OpinionIn(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.get("/me/referrals", response=ReferralPage, exclude_defaults=True)
def entries(
    request: HttpRequest,
    response: HttpResponse,
    page: Page = 1,
    status: referrals.ListStatus | None = None,
    direction: referrals.Direction | None = None,
) -> ReferralPage:
    response["Cache-Control"] = "no-store"
    items, count = referrals.page(current(request).account, page, status, direction)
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


@router.get("/me/referrals/{identity}/case", response=ReferralPage, exclude_defaults=True)
def case_entries(
    request: HttpRequest,
    response: HttpResponse,
    identity: UUID,
    page: Page = 1,
    status: referrals.ListStatus | None = None,
) -> ReferralPage:
    response["Cache-Control"] = "no-store"
    items, count = referrals.case_page(current(request).account, identity, page, status)
    return ReferralPage(items=[ReferralEntry.model_validate(item) for item in items], count=count)


@router.get("/me/referrals/{identity}", response=ReferralDetail, exclude_defaults=True)
def detail(request: HttpRequest, response: HttpResponse, identity: UUID) -> ReferralDetail:
    response["Cache-Control"] = "no-store"
    item = referrals.detail(current(request).account, identity)
    return ReferralDetail(
        **ReferralEntry.model_validate(item.entry).model_dump(),
        summary=item.summary,
        consultation_question=item.consultation_question,
        consent_version=item.consent_version,
        question_only_version=item.question_only_version,
        written_opinion_shared=item.written_opinion_shared,
        alternative_excluded_recipient=item.alternative_excluded_recipient,
        unanswered_expiry=item.unanswered_expiry,
    )


@router.post("/me/referrals/{identity}/alternative", response={201: ReferralId})
def propose_alternative(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: RecipientChoice
) -> Status[ReferralId]:
    response["Cache-Control"] = "no-store"
    referral = referrals.propose_alternative(
        current(request).account, identity, payload.recipient_id, payload.consultation_question
    )
    return Status(201, ReferralId(id=referral))


@router.put("/me/referrals/{identity}/consent", response={204: None})
def approve(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: ReferralApproval
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    referrals.approve(current(request).account, identity, payload.version, payload.days)
    return Status(204, None)


@router.get("/me/referrals/{identity}/goals", response=ReferralGoals)
def goals(request: HttpRequest, response: HttpResponse, identity: UUID) -> referral_goals.State:
    response["Cache-Control"] = "no-store"
    return referral_goals.read(current(request).account, identity)


@router.put("/me/referrals/{identity}/goals", response={204: None})
def share_goals(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: GoalsApproval
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    referral_goals.share(current(request).account, identity, payload.version, payload.revision)
    return Status(204, None)


@router.delete("/me/referrals/{identity}/goals", response={204: None})
def withdraw_goals(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    referral_goals.withdraw(current(request).account, identity)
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


@router.get("/me/referrals/{identity}/written-opinion", response=OpinionOut)
def opinion(request: HttpRequest, response: HttpResponse, identity: UUID) -> opinions.State:
    response["Cache-Control"] = "no-store"
    return opinions.state(current(request).account, identity)


@router.put("/me/referrals/{identity}/written-opinion/consent", response={204: None})
def allow_opinion(request: HttpRequest, identity: UUID, payload: Approval) -> Status[None]:
    opinions.allow(current(request).account, identity, payload.version)
    return Status(204, None)


@router.delete("/me/referrals/{identity}/written-opinion/consent", response={204: None})
def revoke_opinion(request: HttpRequest, identity: UUID) -> Status[None]:
    opinions.revoke(current(request).account, identity)
    return Status(204, None)


@router.post("/me/referrals/{identity}/written-opinion", response={204: None})
def publish_opinion(request: HttpRequest, identity: UUID, payload: OpinionIn) -> Status[None]:
    opinions.publish(current(request).account, identity, payload.text)
    return Status(204, None)


@router.put("/me/referrals/{identity}/written-opinion/share", response={204: None})
def share_opinion(request: HttpRequest, identity: UUID, payload: Approval) -> Status[None]:
    opinions.share(current(request).account, identity, payload.version)
    return Status(204, None)


@router.delete("/me/referrals/{identity}/written-opinion/share", response={204: None})
def withdraw_shared_opinion(request: HttpRequest, identity: UUID) -> Status[None]:
    opinions.stop_sharing(current(request).account, identity)
    return Status(204, None)
