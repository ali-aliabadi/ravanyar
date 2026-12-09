"""Publication and draft access for Ravanyar's editorial learning packs."""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Case, Exists, OuterRef, Q, QuerySet, Subquery, TextField, When
from django.utils import timezone

from core import learning_pack_review
from core.crypto import blind_index
from core.demo_revenue import split_test_subtotal
from core.editorial_resources import published_resource
from core.errors import AccessDeniedError, NotFoundError, WrongStateError
from core.models import (
    Account,
    LearningPack,
    LearningPackAccess,
    LearningPackEdition,
    LearningPackPurchase,
    Role,
)
from core.models.learning_pack import PackArtsTopic, PackAudio, PackReviewStatus, PackVideo
from core.resources import ResourceId
from core.verification import require_role

type RightsBasis = Literal["", "original", "permission"]


@dataclass(frozen=True)
class Content:
    title: str
    description: str
    instructor: str
    outline: str
    lesson_text: str
    free_access: bool
    rights_basis: RightsBasis | None = None
    free_access_days: int | None = None
    price_rial: int | None = None
    paid_access_days: int | None = None
    objectives: list[str] = field(default_factory=list)
    worksheet_text: str | None = None
    audio_id: PackAudio | None = None
    video_id: PackVideo | None = None
    worksheet_download_allowed: bool | None = None
    arts_topic: PackArtsTopic | None = None
    source_id: ResourceId | Literal[""] | None = None


@dataclass(frozen=True)
class Lesson:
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
    source_id: str | None = None


def catalog(arts_topic: PackArtsTopic | None = None) -> QuerySet[LearningPack]:
    edition = LearningPackEdition.objects.filter(pack_id=OuterRef("pk"), number=OuterRef("edition"))
    priced_lesson = edition.filter(price_rial__isnull=False).exclude(lesson_snapshot="")
    rows = LearningPack.objects.filter(published_at__isnull=False)
    if arts_topic:
        rows = rows.filter(arts_topic=arts_topic)
    return (
        rows.annotate(
            has_priced_lesson=Exists(priced_lesson),
            published_reviewed_at=Subquery(edition.values("reviewed_at")[:1]),
        )
        .defer("lesson_text", "worksheet_text")
        .order_by("-published_at", "-id")
    )


def editorial(account: Account) -> QuerySet[LearningPack]:
    require_role(account, Role.ADMIN)
    return LearningPack.objects.defer("lesson_text", "worksheet_text").order_by(
        "-created_at", "-id"
    )


@dataclass(frozen=True)
class InstructorPreview:
    subtotal_rial: str
    platform_rial: str
    instructor_rial: str


def demo_instructor_share(account: Account, identity: UUID, basis_points: int) -> InstructorPreview:
    require_role(account, Role.ADMIN)
    if not settings.PRELAUNCH:
        raise NotFoundError
    subtotal = (
        LearningPack.objects.filter(pk=identity)
        .values_list("demo_activation_subtotal_rial", flat=True)
        .first()
    )
    if subtotal is None:
        raise NotFoundError
    platform, instructor = split_test_subtotal(subtotal, basis_points)
    return InstructorPreview(str(subtotal), str(platform), str(instructor))


def _get(rows: QuerySet[LearningPack], identity: UUID) -> LearningPack:
    pack = rows.filter(pk=identity).first()
    if pack is None:
        raise NotFoundError
    return pack


def read_draft(account: Account, identity: UUID) -> LearningPack:
    require_role(account, Role.ADMIN)
    return _get(LearningPack.objects.all(), identity)


@transaction.atomic
def save(
    account: Account,
    content: Content,
    identity: UUID | None = None,
    *,
    update_duration: bool = True,
    update_offer: bool = True,
    update_objectives: bool = True,
) -> UUID:
    require_role(account, Role.ADMIN)
    fields = asdict(content)
    if content.rights_basis is None:
        del fields["rights_basis"]
    if content.worksheet_text is None:
        del fields["worksheet_text"]
    if content.audio_id is None:
        del fields["audio_id"]
    if content.video_id is None:
        del fields["video_id"]
    if content.worksheet_download_allowed is None:
        del fields["worksheet_download_allowed"]
    if content.arts_topic is None:
        del fields["arts_topic"]
    if content.source_id is None:
        del fields["source_id"]
    if identity is None:
        return LearningPack.objects.create(**fields).pk
    pack = _get(LearningPack.objects.select_for_update(), identity)
    if pack.published_at is not None:
        raise WrongStateError
    if content.free_access and not update_duration:
        del fields["free_access_days"]
    if not content.free_access and not update_offer:
        del fields["price_rial"], fields["paid_access_days"]
    if not update_objectives:
        del fields["objectives"]
    if pack.review_revision and any(getattr(pack, name) != value for name, value in fields.items()):
        fields["review_status"] = PackReviewStatus.STALE
        fields["reviewed_at"] = None
        fields["review_issue"] = ""
    LearningPack.objects.filter(pk=identity).update(**fields)
    return pack.pk


@transaction.atomic
def set_published(account: Account, identity: UUID, published: bool) -> None:
    require_role(account, Role.ADMIN)
    pack = _get(LearningPack.objects.select_for_update(), identity)
    if (pack.published_at is not None) == published:
        return
    pack.published_at = timezone.now() if published else None
    if pack.published_at is not None:
        if not pack.rights_basis or (pack.worksheet_download_allowed and not pack.worksheet_text):
            raise WrongStateError
        if pack.source_id and published_resource(pack.source_id) is None:
            raise WrongStateError
        learning_pack_review.require_for_publication(pack)
        pack.edition += 1
        LearningPackEdition.objects.create(
            pack=pack,
            number=pack.edition,
            published_at=pack.published_at,
            rights_basis=pack.rights_basis,
            objectives=pack.objectives,
            reviewed_at=pack.reviewed_at,
            price_rial=pack.price_rial,
            paid_access_days=pack.paid_access_days,
            lesson_title=pack.title if pack.price_rial is not None else "",
            lesson_snapshot=pack.lesson_text if pack.price_rial is not None else "",
            worksheet_snapshot=pack.worksheet_text if pack.price_rial is not None else "",
            worksheet_download_allowed=pack.worksheet_download_allowed,
            audio_id=pack.audio_id if pack.price_rial is not None else "",
            video_id=pack.video_id if pack.price_rial is not None else "",
            arts_topic=pack.arts_topic,
            source_id=pack.source_id,
        )
    elif pack.review_revision:
        pack.review_status = PackReviewStatus.STALE
        pack.reviewed_at = None
        pack.review_issue = ""
    pack.save(
        update_fields=["published_at", "edition", "review_status", "reviewed_at", "review_issue"]
    )


def editions(account: Account, identity: UUID) -> QuerySet[LearningPackEdition]:
    require_role(account, Role.ADMIN)
    pack = _get(LearningPack.objects.defer("lesson_text"), identity)
    return (
        LearningPackEdition.objects.filter(pack=pack)
        .defer("lesson_snapshot", "worksheet_snapshot")
        .order_by("-number")
    )


def _free_packs() -> QuerySet[LearningPack]:
    return LearningPack.objects.filter(published_at__isnull=False, free_access=True)


def _index(account: Account, identity: UUID) -> str:
    return blind_index(f"learning-pack-access:{account.pk}:{identity}")


def _grants(account: Account, identity: UUID) -> QuerySet[LearningPackAccess]:
    return LearningPackAccess.objects.filter(
        account=account, account__is_active=True, pack_index=_index(account, identity)
    )


def _active(grants: QuerySet[LearningPackAccess]) -> QuerySet[LearningPackAccess]:
    return grants.filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))


def completed_free_lesson(
    account: Account, identity: UUID, edition: int, *, lock: bool = False
) -> bool:
    grants = _active(_grants(account, identity)).filter(completed_edition=edition)
    if lock:
        grants = grants.select_for_update(of=("self",))
    return grants.exists()


def read_lesson(account: Account, identity: UUID) -> Lesson:
    grants = _grants(account, identity)
    active = _active(grants)
    visible_text = Case(When(Exists(active), then="lesson_text"), output_field=TextField())
    worksheet = Case(
        When(~Q(worksheet_text="") & Exists(active), then="worksheet_text"),
        output_field=TextField(),
    )
    audio = Case(When(~Q(audio_id="") & Exists(active), then="audio_id"), output_field=TextField())
    video = Case(When(~Q(video_id="") & Exists(active), then="video_id"), output_field=TextField())
    arts = Case(
        When(~Q(arts_topic="") & Exists(active), then="arts_topic"), output_field=TextField()
    )
    source = Case(
        When(~Q(source_id="") & Exists(active), then="source_id"), output_field=TextField()
    )
    completed = Exists(active.filter(completed_edition=OuterRef("edition")))
    expires_at = Subquery(grants.values("expires_at")[:1])
    row = (
        _free_packs()
        .filter(pk=identity)
        .values_list(
            "title",
            visible_text,
            "edition",
            completed,
            expires_at,
            "free_access_days",
            worksheet,
            audio,
            video,
            Q(worksheet_download_allowed=True) & ~Q(worksheet_text="") & Exists(active),
            arts,
            source,
        )
        .first()
    )
    if row is None:
        raise NotFoundError
    return Lesson(*row)


@transaction.atomic
def claim(account: Account, identity: UUID) -> None:
    if not Account.objects.select_for_update().filter(pk=account.pk, is_active=True).exists():
        raise AccessDeniedError
    pack = _get(_free_packs().select_for_update().defer("lesson_text"), identity)
    now = timezone.now()
    expiry = now + timedelta(days=pack.free_access_days) if pack.free_access_days else None
    grant, created = LearningPackAccess.objects.select_for_update().get_or_create(
        account=account, pack_index=_index(account, identity), defaults={"expires_at": expiry}
    )
    if not created and grant.expires_at is not None and grant.expires_at <= now:
        grant.expires_at = expiry
        grant.save(update_fields=["expires_at"])


@transaction.atomic
def finish_lesson(account: Account, identity: UUID, edition: int, completed: bool) -> None:
    pack = _get(_free_packs().select_for_update().defer("lesson_text"), identity)
    if pack.edition != edition:
        raise WrongStateError
    updated = _active(_grants(account, identity)).update(
        completed_edition=edition if completed else None
    )
    if not updated:
        raise NotFoundError


def release(account: Account, identity: UUID) -> None:
    LearningPackAccess.objects.filter(
        account=account, pack_index=_index(account, identity)
    ).delete()


def forget(account: Account) -> None:
    LearningPackAccess.objects.filter(account=account).delete()
    LearningPackPurchase.objects.filter(client=account).delete()
    LearningPack.objects.filter(reviewer=account).update(
        reviewer=None, review_status=PackReviewStatus.STALE, reviewed_at=None, review_issue=""
    )
