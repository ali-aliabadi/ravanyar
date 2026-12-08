"""Reviewed publisher references for an assessment's name and edition."""

from uuid import UUID

from django.db.models import QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.errors import AccessDeniedError, NotFoundError
from core.models import Account, AssessmentInstrument, Review, Role, TherapistProfile
from core.verification import require_role


def editorial(admin: Account) -> QuerySet[AssessmentInstrument]:
    require_role(admin, Role.ADMIN)
    return AssessmentInstrument.objects.order_by("-reviewed_at", "pk")


def available(therapist: Account) -> QuerySet[AssessmentInstrument]:
    require_role(therapist, Role.THERAPIST)
    if not TherapistProfile.objects.filter(
        account=therapist, account__is_active=True, status=Review.APPROVED
    ).exists():
        raise AccessDeniedError
    return AssessmentInstrument.objects.filter(withdrawn_at=None).order_by("name", "edition")


def register(admin: Account, *, name: str, edition: str, publisher: str, source_url: str) -> UUID:
    require_role(admin, Role.ADMIN)
    reference, _ = AssessmentInstrument.objects.update_or_create(
        name=name,
        edition=edition,
        defaults={
            "publisher": publisher,
            "source_url": source_url,
            "reviewed_at": timezone.now(),
            "withdrawn_at": None,
        },
    )
    return reference.pk


def withdraw(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    if not AssessmentInstrument.objects.filter(pk=identity).update(
        withdrawn_at=Coalesce("withdrawn_at", timezone.now())
    ):
        raise NotFoundError
