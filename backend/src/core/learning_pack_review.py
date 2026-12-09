"""Revision-bound human review of an editorial learning pack draft."""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.crypto import blind_index
from core.errors import AccessDeniedError, NotFoundError, WrongStateError
from core.models import Account, LearningPack, Review, Role
from core.models.learning_pack import PackReviewIssue, PackReviewStatus
from core.verification import require_role


@dataclass(frozen=True)
class Assignment:
    revision: str
    reviewer_id: UUID | None
    status: str
    reviewed_at: datetime | None
    review_issue: str


def _eligible() -> QuerySet[Account]:
    return Account.objects.filter(
        role=Role.THERAPIST, is_active=True, therapist_profile__status=Review.APPROVED
    )


def _revision(pack: LearningPack) -> str:
    values = [
        pack.edition,
        pack.title,
        pack.instructor,
        pack.description,
        pack.outline,
        pack.objectives,
        pack.lesson_text,
        pack.rights_basis,
        pack.free_access,
        pack.free_access_days,
        pack.price_rial,
        pack.paid_access_days,
    ]
    if pack.worksheet_text:
        values.append(pack.worksheet_text)
    if pack.worksheet_download_allowed:
        values.append({"worksheet_download_allowed": True})
    if pack.audio_id:
        values.append({"audio_id": pack.audio_id})
    if pack.video_id:
        values.append({"video_id": pack.video_id})
    if pack.arts_topic:
        values.append({"arts_topic": pack.arts_topic})
    if pack.source_id:
        values.append({"source_id": pack.source_id})
    return blind_index(f"learning-pack-review:{pack.pk}:{json.dumps(values)}")


def _draft(identity: UUID, *, lock: bool = False) -> LearningPack:
    rows = LearningPack.objects.filter(pk=identity, published_at__isnull=True)
    pack = (rows.select_for_update() if lock else rows).first()
    if pack is None:
        raise NotFoundError
    return pack


def assignment(admin: Account, identity: UUID) -> Assignment:
    require_role(admin, Role.ADMIN)
    pack = _draft(identity)
    return Assignment(
        _revision(pack), pack.reviewer_id, pack.review_status, pack.reviewed_at, pack.review_issue
    )


@transaction.atomic
def assign(admin: Account, identity: UUID, revision: str, reviewer_id: UUID | None) -> None:
    require_role(admin, Role.ADMIN)
    if (
        reviewer_id is not None
        and not _eligible().select_for_update(of=("self",)).filter(pk=reviewer_id).exists()
    ):
        raise NotFoundError
    pack = _draft(identity, lock=True)
    if revision != _revision(pack):
        raise WrongStateError
    if reviewer_id is None:
        pack.reviewer_id = None
        pack.review_revision = ""
        pack.review_status = ""
    elif (
        pack.reviewer_id == reviewer_id
        and pack.review_revision == revision
        and pack.review_status != PackReviewStatus.STALE
    ):
        return
    else:
        pack.reviewer_id = reviewer_id
        pack.review_revision = revision
        pack.review_status = PackReviewStatus.PENDING
    pack.reviewed_at = None
    pack.review_issue = ""
    pack.save(
        update_fields=[
            "reviewer",
            "review_revision",
            "review_status",
            "reviewed_at",
            "review_issue",
        ]
    )


def inbox(reviewer: Account) -> QuerySet[LearningPack]:
    if not _eligible().filter(pk=reviewer.pk).exists():
        raise AccessDeniedError
    return (
        LearningPack.objects.filter(reviewer=reviewer, published_at__isnull=True)
        .exclude(review_status=PackReviewStatus.STALE)
        .only("id", "title", "review_status")
        .order_by("title", "id")
    )


def read(reviewer: Account, identity: UUID, *, lock: bool = False) -> LearningPack:
    rows = _eligible()
    if lock:
        rows = rows.select_for_update(of=("self",))
    if not rows.filter(pk=reviewer.pk).exists():
        raise AccessDeniedError
    pack = _draft(identity, lock=lock)
    if (
        pack.reviewer_id != reviewer.pk
        or pack.review_status == PackReviewStatus.STALE
        or pack.review_revision != _revision(pack)
    ):
        raise NotFoundError
    return pack


@transaction.atomic
def decide(
    reviewer: Account,
    identity: UUID,
    revision: str,
    *,
    approved: bool,
    issue: PackReviewIssue | None = None,
) -> None:
    pack = read(reviewer, identity, lock=True)
    if revision != pack.review_revision:
        raise WrongStateError
    pack.review_status = PackReviewStatus.APPROVED if approved else PackReviewStatus.CHANGES
    pack.reviewed_at = (pack.reviewed_at or timezone.now()) if approved else None
    pack.review_issue = "" if approved else issue or ""
    pack.save(update_fields=["review_status", "reviewed_at", "review_issue"])


def require_for_publication(pack: LearningPack) -> None:
    if not pack.review_revision and not (
        pack.audio_id
        or pack.video_id
        or pack.worksheet_download_allowed
        or pack.arts_topic
        or pack.source_id
    ):
        return
    if (
        pack.review_status != PackReviewStatus.APPROVED
        or pack.review_revision != _revision(pack)
        or pack.reviewer_id is None
        or not _eligible().filter(pk=pack.reviewer_id).exists()
    ):
        raise WrongStateError
