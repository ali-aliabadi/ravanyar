"""Reviewed publisher references for an assessment's name and edition."""

from dataclasses import dataclass
from uuid import UUID

from django.db.models import QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.errors import AccessDeniedError, NotFoundError
from core.models import Account, AssessmentInstrument, Review, Role, TherapistProfile
from core.models.assessment_instrument import AssessmentAgeGroup, AssessmentPurpose
from core.verification import require_role


@dataclass(frozen=True)
class Evidence:
    source_url: str
    population: str
    interpretation: str


@dataclass(frozen=True)
class UsageTerms:
    scope: str
    source_url: str


def editorial(admin: Account) -> QuerySet[AssessmentInstrument]:
    require_role(admin, Role.ADMIN)
    return AssessmentInstrument.objects.order_by("-reviewed_at", "pk")


def available(
    therapist: Account,
    *,
    purpose: AssessmentPurpose | None,
    age_group: AssessmentAgeGroup | None,
) -> QuerySet[AssessmentInstrument]:
    require_role(therapist, Role.THERAPIST)
    if not TherapistProfile.objects.filter(
        account=therapist, account__is_active=True, status=Review.APPROVED
    ).exists():
        raise AccessDeniedError
    references = AssessmentInstrument.objects.filter(withdrawn_at=None)
    if purpose is not None:
        references = references.filter(purpose=purpose)
    if age_group is not None:
        references = references.filter(age_group=age_group)
    return references.order_by("name", "edition")


def register(
    admin: Account,
    *,
    name: str,
    edition: str,
    publisher: str,
    source_url: str,
    purpose: AssessmentPurpose | None,
    age_group: AssessmentAgeGroup | None,
    evidence: Evidence | None,
    usage_terms: UsageTerms | None,
) -> UUID:
    require_role(admin, Role.ADMIN)
    defaults = {
        "publisher": publisher,
        "source_url": source_url,
        "reviewed_at": timezone.now(),
        "withdrawn_at": None,
    }
    if purpose is not None:
        defaults["purpose"] = purpose
    if age_group is not None:
        defaults["age_group"] = age_group
    if evidence is not None:
        defaults.update(
            evidence_url=evidence.source_url,
            evidence_population=evidence.population,
            interpretation=evidence.interpretation,
        )
    if usage_terms is not None:
        defaults.update(usage_scope=usage_terms.scope, usage_terms_url=usage_terms.source_url)
    reference, _ = AssessmentInstrument.objects.update_or_create(
        name=name, edition=edition, defaults=defaults
    )
    return reference.pk


def withdraw(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    if not AssessmentInstrument.objects.filter(pk=identity).update(
        withdrawn_at=Coalesce("withdrawn_at", timezone.now())
    ):
        raise NotFoundError
