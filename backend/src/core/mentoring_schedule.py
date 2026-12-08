"""Shared overlap query for published clinical slots and academic sessions."""

from datetime import datetime, timedelta

from django.db.models import QuerySet

from core.models import MentorRequest

ACADEMIC_SESSION = timedelta(minutes=30)


def overlapping(start: datetime, end: datetime) -> QuerySet[MentorRequest]:
    return MentorRequest.objects.filter(
        confirmed_at__isnull=False,
        proposed_start__gt=start - ACADEMIC_SESSION,
        proposed_start__lt=end,
    )
