"""Optional public academic mentoring topics for approved professional profiles."""

from django.db import transaction
from django.db.models import F, QuerySet

from core.errors import NotFoundError
from core.models import Account, MentoringTopic, MentorListing, Review, Role, TherapistProfile
from core.verification import require_role


def browse(topic: MentoringTopic | None) -> QuerySet[MentorListing]:
    rows = MentorListing.objects.filter(
        profile__status=Review.APPROVED,
        profile__account__is_active=True,
        profile__account__role=Role.THERAPIST,
    )
    if topic is not None:
        rows = rows.filter(topics__contains=[topic])
    return (
        rows.select_related("profile")
        .only("topics", "profile__display_name", "profile__title")
        .order_by(F("profile__reviewed_at").desc(nulls_last=True), "pk")
    )


def own_topics(account: Account) -> list[MentoringTopic]:
    require_role(account, Role.THERAPIST)
    listing = MentorListing.objects.filter(profile_id=account.pk).first()
    return [MentoringTopic(topic) for topic in listing.topics] if listing else []


@transaction.atomic
def set_topics(account: Account, topics: list[MentoringTopic]) -> None:
    require_role(account, Role.THERAPIST)
    if not Account.objects.select_for_update().filter(pk=account.pk, is_active=True).exists():
        raise NotFoundError
    if not topics:
        MentorListing.objects.filter(profile_id=account.pk).delete()
        return
    if not TherapistProfile.objects.filter(pk=account.pk, status=Review.APPROVED).exists():
        raise NotFoundError
    MentorListing.objects.update_or_create(
        profile_id=account.pk, defaults={"topics": list(dict.fromkeys(topics))}
    )
