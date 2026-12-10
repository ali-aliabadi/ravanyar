from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from pydantic import Field, StrictBool, StringConstraints, model_validator

from core import academic_progress, editorial_resources, reading_progress, resources
from core.auth import current
from core.reading_progress import Feedback
from core.resources import Resource, ResourceId, Topic

router = Router()


class Topics(Schema):
    topics: Annotated[list[Topic], Field(max_length=len(Topic))]
    reviewed_only: StrictBool = False


class Progress(Schema):
    items: dict[ResourceId, Feedback | None]


class AcademicStudyMark(Schema):
    studied: StrictBool


class DismissalChange(Schema):
    resource: ResourceId
    dismissed: StrictBool


class ProgressChange(Schema):
    complete: StrictBool
    feedback: Feedback | None = None

    @model_validator(mode="after")
    def has_completed(self) -> "ProgressChange":
        if not self.complete and self.feedback is not None:
            raise ValueError("Feedback requires a saved reading mark")
        return self


class EditorReviewIn(Schema):
    catalog_fingerprint: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


@router.get("/resources", response=list[Resource])
def catalog(request: HttpRequest, response: HttpResponse) -> list[Resource]:
    response["Cache-Control"] = "no-store"
    return editorial_resources.catalog()


@router.get("/admin/resource-reviews", response=list[editorial_resources.ReviewItem])
def editor_catalog(
    request: HttpRequest, response: HttpResponse
) -> list[editorial_resources.ReviewItem]:
    response["Cache-Control"] = "no-store"
    return editorial_resources.reviews(current(request).account)


@router.put("/admin/resource-reviews/{identity}", response={204: None})
def mark_reviewed(
    request: HttpRequest, identity: ResourceId, payload: EditorReviewIn
) -> Status[None]:
    editorial_resources.mark_reviewed(
        current(request).account, identity, payload.catalog_fingerprint
    )
    return Status(204, None)


@router.delete("/admin/resource-reviews/{identity}", response={204: None})
def clear_review(request: HttpRequest, identity: ResourceId) -> Status[None]:
    editorial_resources.clear(current(request).account, identity)
    return Status(204, None)


@router.post("/admin/resource-reviews/{identity}/withdraw", response={204: None})
def withdraw(request: HttpRequest, identity: ResourceId) -> Status[None]:
    editorial_resources.withdraw(current(request).account, identity)
    return Status(204, None)


@router.post("/admin/resource-reviews/{identity}/restore", response={204: None})
def restore(request: HttpRequest, identity: ResourceId, payload: EditorReviewIn) -> Status[None]:
    editorial_resources.mark_reviewed(
        current(request).account, identity, payload.catalog_fingerprint, restore=True
    )
    return Status(204, None)


@router.get("/me/explore-preferences", response=Topics, exclude_defaults=True)
def own_topics(request: HttpRequest, response: HttpResponse) -> Topics:
    response["Cache-Control"] = "no-store"
    return Topics.model_validate(resources.preferences(current(request).account))


@router.put("/me/explore-preferences", response={204: None})
def set_topics(request: HttpRequest, response: HttpResponse, payload: Topics) -> Status[None]:
    response["Cache-Control"] = "no-store"
    reviewed_only = payload.reviewed_only if "reviewed_only" in payload.model_fields_set else None
    resources.set_preferences(current(request).account, payload.topics, reviewed_only)
    return Status(204, None)


@router.get("/me/explore-dismissals", response=list[ResourceId])
def own_dismissals(request: HttpRequest, response: HttpResponse) -> list[ResourceId]:
    response["Cache-Control"] = "no-store"
    return resources.dismissals(current(request).account)


@router.put("/me/explore-dismissals", response={204: None})
def set_dismissal(
    request: HttpRequest, response: HttpResponse, payload: DismissalChange
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    resources.set_dismissal(current(request).account, payload.resource, payload.dismissed)
    return Status(204, None)


@router.get("/me/explore-progress", response=Progress)
def progress(request: HttpRequest, response: HttpResponse) -> Progress:
    response["Cache-Control"] = "no-store"
    return Progress(items=reading_progress.get(current(request).account))


@router.get("/me/academic-study-progress", response=list[academic_progress.Material])
def academic_study(
    request: HttpRequest, response: HttpResponse
) -> list[academic_progress.Material]:
    response["Cache-Control"] = "no-store"
    return academic_progress.studied(current(request).account)


@router.put("/me/academic-study-progress/{material}", response={204: None})
def set_academic_study(
    request: HttpRequest,
    response: HttpResponse,
    material: academic_progress.Material,
    payload: AcademicStudyMark,
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    academic_progress.set_studied(current(request).account, material, payload.studied)
    return Status(204, None)


@router.put("/me/explore-progress/{resource_id}", response={204: None})
def set_progress(
    request: HttpRequest, response: HttpResponse, resource_id: ResourceId, payload: ProgressChange
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    reading_progress.update(
        current(request).account, resource_id, payload.complete, payload.feedback
    )
    return Status(204, None)
