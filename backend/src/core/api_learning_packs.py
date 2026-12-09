from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from django.conf import settings
from django.db.models import QuerySet, Value
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, StrictBool, StringConstraints, model_validator

from core import (
    learning_pack_feedback,
    learning_pack_gateway,
    learning_pack_media,
    learning_packs,
    zarinpal,
)
from core.auth import current
from core.editorial_resources import published_resource
from core.errors import NotFoundError
from core.models import LearningPack, LearningPackEdition
from core.models.learning_pack import PackArtsTopic, PackAudio, PackVideo
from core.resources import Resource, ResourceId

router = Router()
type Objective = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=140)
]


class PackOverview(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)
    ]
    instructor: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    outline: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    objectives: list[Objective] = Field(default_factory=list, max_length=5)
    free_access: StrictBool = False
    free_access_days: Annotated[int, Field(strict=True, ge=1, le=365)] | None = None
    price_rial: Annotated[int, Field(strict=True, ge=zarinpal.MIN_AMOUNT, le=10**12)] | None = None
    paid_access_days: Annotated[int, Field(strict=True, ge=1, le=365)] | None = None


class DraftIn(PackOverview):
    lesson_text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)
    ]
    rights_basis: learning_packs.RightsBasis | None = None
    audio_id: PackAudio | None = None
    video_id: PackVideo | None = None
    worksheet_download_allowed: StrictBool | None = None
    arts_topic: PackArtsTopic | None = None
    source_id: ResourceId | Literal[""] | None = None
    worksheet_text: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=6000)] | None
    ) = None

    @model_validator(mode="after")
    def access_terms_match_offer(self) -> Self:
        if self.free_access_days is not None and not self.free_access:
            raise ValueError("An access duration requires a free lesson.")
        if (self.price_rial is None) != (self.paid_access_days is None):
            raise ValueError("A paid offer requires a price and an access term.")
        if self.price_rial is not None and self.free_access:
            raise ValueError("Choose either free access or a paid offer.")
        return self


class PackId(Schema):
    id: UUID


class PackSummary(PackOverview, PackId):
    published_at: datetime | None
    edition: int
    sandbox_checkout_available: bool = False
    live_checkout_available: bool = False
    demo_checkout_available: bool = False
    reviewed_at: datetime | None = None

    @staticmethod
    def resolve_sandbox_checkout_available(pack: LearningPack) -> bool:
        return bool(getattr(pack, "has_priced_lesson", False) and zarinpal.enabled())

    @staticmethod
    def resolve_live_checkout_available(pack: LearningPack) -> bool:
        return (
            getattr(pack, "has_priced_lesson", False)
            and zarinpal.learning_pack_mode() == zarinpal.Mode.LIVE
        )

    @staticmethod
    def resolve_demo_checkout_available(pack: LearningPack) -> bool:
        return bool(
            getattr(pack, "test_checkout", False) and getattr(pack, "has_priced_lesson", False)
        )

    @staticmethod
    def resolve_reviewed_at(pack: LearningPack) -> datetime | None:
        value: datetime | None = getattr(pack, "published_reviewed_at", pack.reviewed_at)
        return value


class DemoPackActivity(Schema):
    count: int
    subtotal_rial: int


class EditorialPackSummary(PackSummary):
    rights_basis: learning_packs.RightsBasis
    review_status: str
    demo_activity: DemoPackActivity | None = None

    @staticmethod
    def resolve_demo_activity(pack: LearningPack) -> DemoPackActivity | None:
        if not settings.PRELAUNCH:
            return None
        return DemoPackActivity(
            count=pack.demo_activation_count,
            subtotal_rial=pack.demo_activation_subtotal_rial,
        )


class EditionOut(Schema):
    number: int
    published_at: datetime
    rights_basis: learning_packs.RightsBasis
    objectives: list[Objective] = Field(default_factory=list, max_length=5)
    reviewed_at: datetime | None = None
    price_rial: int | None = None
    paid_access_days: int | None = None
    arts_topic: PackArtsTopic = PackArtsTopic.NONE


class LessonOut(Schema):
    title: str
    lesson_text: str | None
    edition: int
    completed: bool
    expires_at: datetime | None
    free_access_days: int | None
    worksheet_text: str | None = None
    audio_id: str | None = None
    video_id: str | None = None
    worksheet_download_allowed: bool = False
    arts_topic: str | None = None
    source_resource: Resource | None = None
    anonymous_feedback_available: bool = False

    @staticmethod
    def resolve_source_resource(lesson: learning_packs.Lesson) -> Resource | None:
        return published_resource(lesson.source_id)

    @staticmethod
    def resolve_anonymous_feedback_available(lesson: learning_packs.Lesson) -> bool:
        return bool(settings.PRELAUNCH and lesson.completed)


class LessonCompletion(Schema):
    edition: Annotated[int, Field(strict=True, gt=0)]
    completed: StrictBool


class LessonFeedback(Schema):
    edition: Annotated[int, Field(strict=True, gt=0)]
    version: Annotated[str, StringConstraints(max_length=32)]
    helpful: StrictBool


@router.get("/learning-packs", response=list[PackSummary])
@paginate(PageNumberPagination, page_size=20)
def browse(
    request: HttpRequest, response: HttpResponse, arts_topic: PackArtsTopic | None = None
) -> QuerySet[LearningPack]:
    response["Cache-Control"] = "no-store"
    available = learning_pack_gateway.demo_available(current(request).account)
    return learning_packs.catalog(arts_topic).annotate(test_checkout=Value(available))


@router.get("/learning-packs/{identity}/access", response=LessonOut, exclude_defaults=True)
def lesson(request: HttpRequest, identity: UUID, response: HttpResponse) -> learning_packs.Lesson:
    response["Cache-Control"] = "no-store"
    return learning_packs.read_lesson(current(request).account, identity)


@router.get("/learning-packs/{identity}/access/audio")
def lesson_audio(request: HttpRequest, identity: UUID, edition: int) -> HttpResponse:
    lesson = learning_packs.read_lesson(current(request).account, identity)
    if lesson.edition != edition:
        raise NotFoundError
    return learning_pack_media.audio_response(lesson.audio_id)


@router.get("/learning-packs/{identity}/access/video")
def lesson_video(request: HttpRequest, identity: UUID, edition: int) -> HttpResponse:
    account = current(request).account
    lesson = learning_packs.read_lesson(account, identity)
    if lesson.edition != edition:
        raise NotFoundError
    return learning_pack_media.learner_video_response(
        lesson.video_id, account_id=account.pk, reference=identity, edition=lesson.edition
    )


@router.get("/learning-packs/{identity}/access/worksheet")
def lesson_worksheet(request: HttpRequest, identity: UUID, edition: int) -> HttpResponse:
    account = current(request).account
    lesson = learning_packs.read_lesson(account, identity)
    if lesson.edition != edition:
        raise NotFoundError
    return learning_pack_media.worksheet_response(
        lesson.worksheet_text,
        lesson.worksheet_download_allowed,
        account_id=account.pk,
        reference=identity,
        edition=lesson.edition,
    )


@router.post("/learning-packs/{identity}/access", response={204: None})
def claim(request: HttpRequest, identity: UUID) -> Status[None]:
    learning_packs.claim(current(request).account, identity)
    return Status(204, None)


@router.delete("/learning-packs/{identity}/access", response={204: None})
def release(request: HttpRequest, identity: UUID) -> Status[None]:
    learning_packs.release(current(request).account, identity)
    return Status(204, None)


@router.put("/learning-packs/{identity}/completion", response={204: None})
def complete(request: HttpRequest, identity: UUID, payload: LessonCompletion) -> Status[None]:
    learning_packs.finish_lesson(
        current(request).account, identity, payload.edition, payload.completed
    )
    return Status(204, None)


@router.get("/learning-packs/{identity}/anonymous-feedback", response=learning_pack_feedback.State)
def feedback_state(
    request: HttpRequest, identity: UUID, response: HttpResponse
) -> learning_pack_feedback.State:
    response["Cache-Control"] = "no-store"
    return learning_pack_feedback.state(current(request).account, identity)


@router.post("/learning-packs/{identity}/anonymous-feedback", response={204: None})
def submit_feedback(request: HttpRequest, identity: UUID, payload: LessonFeedback) -> Status[None]:
    learning_pack_feedback.submit(
        current(request).account, identity, payload.edition, payload.version, payload.helpful
    )
    return Status(204, None)


@router.get("/admin/learning-packs", response=list[EditorialPackSummary])
@paginate(PageNumberPagination, page_size=20)
def list_for_editing(request: HttpRequest, response: HttpResponse) -> QuerySet[LearningPack]:
    response["Cache-Control"] = "no-store"
    return learning_packs.editorial(current(request).account)


@router.get(
    "/admin/learning-packs/{identity}/demo-instructor-share",
    response=learning_packs.InstructorPreview,
)
def demo_instructor_share(
    request: HttpRequest,
    response: HttpResponse,
    identity: UUID,
    basis_points: Annotated[int, Field(ge=0, le=10000)],
) -> learning_packs.InstructorPreview:
    response["Cache-Control"] = "no-store"
    return learning_packs.demo_instructor_share(current(request).account, identity, basis_points)


@router.get(
    "/admin/learning-packs/{identity}/editions", response=list[EditionOut], exclude_defaults=True
)
@paginate(PageNumberPagination, page_size=20)
def editions(
    request: HttpRequest, identity: UUID, response: HttpResponse
) -> QuerySet[LearningPackEdition]:
    response["Cache-Control"] = "no-store"
    return learning_packs.editions(current(request).account, identity)


@router.get(
    "/admin/learning-packs/{identity}/editions/{number}/feedback",
    response=learning_pack_feedback.Report,
)
def feedback_report(
    request: HttpRequest, identity: UUID, number: int, response: HttpResponse
) -> learning_pack_feedback.Report:
    response["Cache-Control"] = "no-store"
    return learning_pack_feedback.report(current(request).account, identity, number)


@router.get("/admin/learning-packs/{identity}", response=DraftIn)
def draft(request: HttpRequest, identity: UUID, response: HttpResponse) -> LearningPack:
    response["Cache-Control"] = "no-store"
    return learning_packs.read_draft(current(request).account, identity)


@router.post("/admin/learning-packs", response={201: PackId})
def create(request: HttpRequest, payload: DraftIn) -> Status[PackId]:
    identity = learning_packs.save(
        current(request).account, learning_packs.Content(**payload.model_dump())
    )
    return Status(201, PackId(id=identity))


@router.put("/admin/learning-packs/{identity}", response={204: None})
def edit(request: HttpRequest, identity: UUID, payload: DraftIn) -> Status[None]:
    learning_packs.save(
        current(request).account,
        learning_packs.Content(**payload.model_dump()),
        identity,
        update_duration="free_access_days" in payload.model_fields_set,
        update_offer=bool({"price_rial", "paid_access_days"} & payload.model_fields_set),
        update_objectives="objectives" in payload.model_fields_set,
    )
    return Status(204, None)


@router.post("/admin/learning-packs/{identity}/publish", response={204: None})
def publish(request: HttpRequest, identity: UUID) -> Status[None]:
    learning_packs.set_published(current(request).account, identity, True)
    return Status(204, None)


@router.delete("/admin/learning-packs/{identity}/publish", response={204: None})
def withdraw(request: HttpRequest, identity: UUID) -> Status[None]:
    learning_packs.set_published(current(request).account, identity, False)
    return Status(204, None)
