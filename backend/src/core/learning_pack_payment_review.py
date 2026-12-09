"""Administrative review for confirmed payments that could not grant access."""

from uuid import UUID

from django.db.models import QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.errors import NotFoundError
from core.models import Account, LearningPackPurchase, PackPurchaseStatus, Role
from core.verification import require_role


def _unmatched() -> QuerySet[LearningPackPurchase]:
    return LearningPackPurchase.objects.filter(
        status=PackPurchaseStatus.REVIEW, verified_at__isnull=False
    )


def review_queue(admin: Account) -> QuerySet[LearningPackPurchase]:
    require_role(admin, Role.ADMIN)
    return (
        _unmatched()
        .filter(reviewed_at=None)
        .only("id", "verified_at")
        .order_by("verified_at", "id")
    )


def acknowledge(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    if (
        not _unmatched()
        .filter(pk=identity)
        .update(reviewed_at=Coalesce("reviewed_at", timezone.now()))
    ):
        raise NotFoundError
