"""Publication and draft access for Ravanyar's editorial learning packs."""

from dataclasses import asdict, dataclass
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.errors import NotFoundError, WrongStateError
from core.models import Account, LearningPack, Role
from core.verification import require_role


@dataclass(frozen=True)
class Content:
    title: str
    description: str
    instructor: str
    outline: str
    lesson_text: str


def catalog() -> QuerySet[LearningPack]:
    return (
        LearningPack.objects.filter(published_at__isnull=False)
        .defer("lesson_text")
        .order_by("-published_at", "-id")
    )


def editorial(account: Account) -> QuerySet[LearningPack]:
    require_role(account, Role.ADMIN)
    return LearningPack.objects.defer("lesson_text").order_by("-created_at", "-id")


def _get(rows: QuerySet[LearningPack], identity: UUID) -> LearningPack:
    pack = rows.filter(pk=identity).first()
    if pack is None:
        raise NotFoundError
    return pack


def read_draft(account: Account, identity: UUID) -> LearningPack:
    require_role(account, Role.ADMIN)
    return _get(LearningPack.objects.all(), identity)


@transaction.atomic
def save(account: Account, content: Content, identity: UUID | None = None) -> UUID:
    require_role(account, Role.ADMIN)
    fields = asdict(content)
    if identity is None:
        return LearningPack.objects.create(**fields).pk
    pack = _get(LearningPack.objects.select_for_update(), identity)
    if pack.published_at is not None:
        raise WrongStateError
    LearningPack.objects.filter(pk=identity).update(**fields)
    return pack.pk


@transaction.atomic
def set_published(account: Account, identity: UUID, published: bool) -> None:
    require_role(account, Role.ADMIN)
    pack = _get(LearningPack.objects.select_for_update(), identity)
    if (pack.published_at is not None) != published:
        pack.published_at = timezone.now() if published else None
        pack.save(update_fields=["published_at"])
