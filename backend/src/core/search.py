"""Client search for approved therapists (SPEC-0004). Services.

The search text says what a person is looking for help with: never log or store it.
"""

from uuid import UUID

from django.db.models import CharField, Exists, F, Func, OuterRef, QuerySet, Value
from django.db.models.functions import Concat, Replace
from django.utils import timezone

from core import booking
from core.errors import NotFoundError
from core.models import Review, Slot, Specialty, TherapistProfile

# Keyboards differ: Arabic yeh/kaf and the half-space (ZWNJ) must not decide a match.
VARIANTS = {"ي": "ی", "ك": "ک", "‌": ""}


def normalise(text: str) -> str:
    for old, new in VARIANTS.items():
        text = text.replace(old, new)
    return text.strip()


def _approved() -> QuerySet[TherapistProfile]:
    return TherapistProfile.objects.filter(
        status=Review.APPROVED, account__is_active=True
    ).order_by(F("reviewed_at").desc(nulls_last=True), "pk")


def search(
    q: str, specialty: Specialty | None = None, *, available_soon: bool = False
) -> QuerySet[TherapistProfile]:
    """Approved profiles matching the supplied filters, newest approval first."""
    profiles = _approved()
    if specialty:
        profiles = profiles.filter(specialties__contains=[specialty])
    if available_soon:
        week_end = timezone.now() + booking.WEEK
        soon = booking.bookable_slots().filter(
            therapist_id=OuterRef("account_id"), start_at__lt=week_end
        )
        profiles = profiles.filter(Exists(soon))
    q = normalise(q)
    if not q:
        return profiles
    text: Func = Concat("display_name", Value(" "), "title", output_field=CharField())
    for old, new in VARIANTS.items():
        text = Replace(text, Value(old), Value(new))
    return profiles.annotate(text=text).filter(text__icontains=q)


def public_profile(therapist_id: UUID) -> TherapistProfile:
    """Not approved and not existing look the same: 404."""
    profile = _approved().filter(pk=therapist_id).first()
    if profile is None:
        raise NotFoundError
    return profile


def open_slots(therapist_id: UUID) -> QuerySet[Slot]:
    """404 unless the therapist is approved, as their public profile is."""
    public_profile(therapist_id)
    return booking.bookable_slots().filter(therapist_id=therapist_id).order_by("start_at")
