from datetime import datetime
from typing import Annotated
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, StrictBool

from core import (
    learning_pack_checkout,
    learning_pack_feedback,
    learning_pack_media,
    learning_pack_payment_review,
    learning_pack_progress,
    zarinpal,
)
from core.api_learning_packs import LessonFeedback
from core.auth import current
from core.editorial_resources import published_resource
from core.models import LearningPackPurchase, PackPurchaseStatus
from core.resources import Resource

router = Router()


class LearningPackCheckoutIn(Schema):
    pack_id: UUID
    edition: Annotated[int, Field(strict=True, gt=0, le=2147483647)]
    expected_amount: Annotated[int, Field(strict=True, gt=0)] | None = None


class LearningPackCheckoutStarted(Schema):
    id: UUID
    amount: int
    payment_url: str


class LearningPackDemoIn(Schema):
    pack_id: UUID
    edition: Annotated[int, Field(strict=True, gt=0, le=2147483647)]
    expected_amount: Annotated[int, Field(strict=True, gt=0)]


class PurchaseSummary(Schema):
    id: UUID
    status: PackPurchaseStatus
    created_at: datetime
    access_until: datetime | None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    demo: bool = False


class LearningPackPaymentReceipt(Schema):
    id: UUID
    status: PackPurchaseStatus
    amount: int
    edition: int
    reference: str | None
    access_until: datetime | None
    reviewed_at: datetime | None
    can_resume: bool = False
    completed_at: datetime | None = None
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    demo: bool = False


class Lesson(Schema):
    title: str
    text: str
    edition: int
    completed_at: datetime | None
    worksheet_text: str | None = None
    audio_id: str | None = None
    video_id: str | None = None
    worksheet_download_allowed: bool = False
    arts_topic: str | None = None
    source_resource: Resource | None = None
    anonymous_feedback_available: bool = False

    @staticmethod
    def resolve_source_resource(lesson: learning_pack_checkout.Lesson) -> Resource | None:
        return published_resource(lesson.source_id)


class CompletionIn(Schema):
    complete: StrictBool


class Completion(Schema):
    completed_at: datetime | None


class LearningPackPaymentReview(Schema):
    id: UUID
    verified_at: datetime
    gateway_mode: zarinpal.Mode = zarinpal.Mode.SANDBOX
    can_reconcile: bool = False


class LearningPackReconciliation(Schema):
    id: UUID
    amount: int
    verified_at: datetime
    reference: str


@router.post("/me/learning-pack-purchases", response={201: LearningPackCheckoutStarted})
def start(
    request: HttpRequest, response: HttpResponse, payload: LearningPackCheckoutIn
) -> Status[LearningPackCheckoutStarted]:
    response["Cache-Control"] = "no-store"
    started = learning_pack_checkout.start(
        current(request).account, payload.pack_id, payload.edition, payload.expected_amount
    )
    return Status(201, LearningPackCheckoutStarted.model_validate(started))


@router.post(
    "/me/learning-pack-purchases/test-order",
    response={201: LearningPackPaymentReceipt},
    exclude_defaults=True,
)
def demonstrate(
    request: HttpRequest, response: HttpResponse, payload: LearningPackDemoIn
) -> Status[LearningPackPaymentReceipt]:
    response["Cache-Control"] = "no-store"
    receipt = learning_pack_checkout.demonstrate(
        current(request).account, payload.pack_id, payload.edition, payload.expected_amount
    )
    return Status(201, LearningPackPaymentReceipt.model_validate(receipt))


@router.post("/me/learning-pack-purchases/{identity}/resume", response=LearningPackCheckoutStarted)
def resume(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> LearningPackCheckoutStarted:
    response["Cache-Control"] = "no-store"
    started = learning_pack_checkout.resume(current(request).account, identity)
    return LearningPackCheckoutStarted.model_validate(started)


@router.get("/me/learning-pack-purchases", response=list[PurchaseSummary], exclude_defaults=True)
@paginate(PageNumberPagination, page_size=20)
def history(request: HttpRequest, response: HttpResponse) -> QuerySet[LearningPackPurchase]:
    response["Cache-Control"] = "no-store"
    return learning_pack_checkout.history(current(request).account).only(
        "id", "status", "created_at", "access_until", "gateway_mode", "demo"
    )


@router.get(
    "/me/learning-pack-purchases/{identity}",
    response=LearningPackPaymentReceipt,
    exclude_defaults=True,
)
def receipt(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> learning_pack_checkout.Receipt:
    response["Cache-Control"] = "no-store"
    return learning_pack_checkout.receipt(current(request).account, identity)


@router.post(
    "/me/learning-pack-purchases/{identity}/verify",
    response=LearningPackPaymentReceipt,
    exclude_defaults=True,
)
def verify(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> learning_pack_checkout.Receipt:
    response["Cache-Control"] = "no-store"
    return learning_pack_checkout.verify(current(request).account, identity)


@router.get("/me/learning-pack-purchases/{identity}/lesson", response=Lesson, exclude_defaults=True)
def lesson(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> learning_pack_checkout.Lesson:
    response["Cache-Control"] = "no-store"
    return learning_pack_checkout.lesson(current(request).account, identity)


@router.get("/me/learning-pack-purchases/{identity}/lesson/audio")
def lesson_audio(request: HttpRequest, identity: UUID) -> HttpResponse:
    lesson = learning_pack_checkout.lesson(current(request).account, identity)
    return learning_pack_media.audio_response(lesson.audio_id)


@router.get("/me/learning-pack-purchases/{identity}/lesson/video")
def lesson_video(request: HttpRequest, identity: UUID) -> HttpResponse:
    account = current(request).account
    lesson = learning_pack_checkout.lesson(account, identity)
    return learning_pack_media.learner_video_response(
        lesson.video_id, account_id=account.pk, reference=identity, edition=lesson.edition
    )


@router.get("/me/learning-pack-purchases/{identity}/lesson/worksheet")
def lesson_worksheet(request: HttpRequest, identity: UUID) -> HttpResponse:
    account = current(request).account
    lesson = learning_pack_checkout.lesson(account, identity)
    return learning_pack_media.worksheet_response(
        lesson.worksheet_text,
        lesson.worksheet_download_allowed,
        account_id=account.pk,
        reference=identity,
        edition=lesson.edition,
    )


@router.put("/me/learning-pack-purchases/{identity}/completion", response=Completion)
def completion(
    request: HttpRequest, response: HttpResponse, identity: UUID, payload: CompletionIn
) -> Completion:
    response["Cache-Control"] = "no-store"
    completed = learning_pack_progress.mark(current(request).account, identity, payload.complete)
    return Completion(completed_at=completed)


@router.get(
    "/me/learning-pack-purchases/{identity}/anonymous-feedback",
    response=learning_pack_feedback.State,
)
def purchase_feedback_state(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> learning_pack_feedback.State:
    response["Cache-Control"] = "no-store"
    return learning_pack_feedback.test_purchase_state(current(request).account, identity)


@router.post("/me/learning-pack-purchases/{identity}/anonymous-feedback", response={204: None})
def purchase_feedback(
    request: HttpRequest, identity: UUID, payload: LessonFeedback
) -> Status[None]:
    learning_pack_feedback.submit_test_purchase(
        current(request).account, identity, payload.edition, payload.version, payload.helpful
    )
    return Status(204, None)


@router.get(
    "/admin/learning-pack-payment-reviews",
    response=list[LearningPackPaymentReview],
    exclude_defaults=True,
)
@paginate(PageNumberPagination, page_size=20)
def review_queue(request: HttpRequest, response: HttpResponse) -> QuerySet[LearningPackPurchase]:
    response["Cache-Control"] = "no-store"
    return learning_pack_payment_review.review_queue(current(request).account)


@router.get(
    "/admin/learning-pack-payment-reviews/{identity}/reference",
    response=LearningPackReconciliation,
)
def reconciliation(
    request: HttpRequest, response: HttpResponse, identity: UUID
) -> learning_pack_payment_review.Reconciliation:
    response["Cache-Control"] = "no-store"
    return learning_pack_payment_review.reconciliation_reference(current(request).account, identity)


@router.post("/admin/learning-pack-payment-reviews/{identity}", response={204: None})
def acknowledge(request: HttpRequest, response: HttpResponse, identity: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    learning_pack_payment_review.acknowledge(current(request).account, identity)
    return Status(204, None)
