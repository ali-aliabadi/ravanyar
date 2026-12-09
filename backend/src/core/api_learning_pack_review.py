from datetime import datetime
from typing import Self
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import StrictBool, model_validator

from core import learning_pack_media, learning_pack_review
from core.api_marketplace import ListingRevision
from core.auth import current
from core.editorial_resources import published_resource
from core.models import LearningPack
from core.models.learning_pack import PackReviewIssue
from core.resources import Resource

router = Router()


class AssignReview(ListingRevision):
    reviewer_id: UUID | None


class AssignmentOut(ListingRevision):
    reviewer_id: UUID | None
    status: str
    reviewed_at: datetime | None
    review_issue: str


class DraftRow(Schema):
    id: UUID
    title: str
    review_status: str


class ReviewableDraft(DraftRow):
    instructor: str
    description: str
    outline: str
    objectives: list[str]
    lesson_text: str
    worksheet_text: str = ""
    worksheet_download_allowed: bool = False
    audio_id: str = ""
    video_id: str = ""
    arts_topic: str = ""
    source_resource: Resource | None = None
    review_revision: str
    review_issue: str

    @staticmethod
    def resolve_source_resource(pack: LearningPack) -> Resource | None:
        return published_resource(pack.source_id)


class Verdict(ListingRevision):
    approved: StrictBool
    issue: PackReviewIssue | None = None

    @model_validator(mode="after")
    def issue_is_for_changes(self) -> Self:
        if self.approved and self.issue is not None:
            raise ValueError("An approval cannot request a correction")
        return self


@router.get("/admin/learning-packs/{identity}/review", response=AssignmentOut)
def assignment(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> learning_pack_review.Assignment:
    response["Cache-Control"] = "no-store"
    return learning_pack_review.assignment(current(request).account, identity)


@router.put("/admin/learning-packs/{identity}/review", response={204: None})
def assign(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: AssignReview
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    learning_pack_review.assign(
        current(request).account, identity, payload.revision, payload.reviewer_id
    )
    return Status(204, None)


@router.get("/me/learning-pack-reviews", response=list[DraftRow])
@paginate(PageNumberPagination, page_size=20)
def inbox(request: HttpRequest, response: HttpResponse) -> QuerySet[LearningPack]:
    response["Cache-Control"] = "no-store"
    return learning_pack_review.inbox(current(request).account)


@router.get("/me/learning-pack-reviews/{identity}", response=ReviewableDraft)
def draft(request: HttpRequest, response: HttpResponse, identity: UUID) -> LearningPack:
    response["Cache-Control"] = "no-store"
    return learning_pack_review.read(current(request).account, identity)


@router.get("/me/learning-pack-reviews/{identity}/audio")
def draft_audio(request: HttpRequest, identity: UUID) -> HttpResponse:
    pack = learning_pack_review.read(current(request).account, identity)
    return learning_pack_media.audio_response(pack.audio_id)


@router.get("/me/learning-pack-reviews/{identity}/video")
def draft_video(request: HttpRequest, identity: UUID) -> HttpResponse:
    pack = learning_pack_review.read(current(request).account, identity)
    return learning_pack_media.video_response(pack.video_id)


@router.put("/me/learning-pack-reviews/{identity}", response={204: None})
def decide(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: Verdict
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    learning_pack_review.decide(
        current(request).account,
        identity,
        payload.revision,
        approved=payload.approved,
        issue=payload.issue,
    )
    return Status(204, None)
