from uuid import uuid4

from django.db import models

from core.models.accounts import Account
from core.models.practice import MentoringTopic


class MentorRequestStatus(models.TextChoices):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    ENDED = "ended"


class MentorRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    learner = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+")
    mentor = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+")
    topic = models.CharField(max_length=20, choices=MentoringTopic.choices)
    status = models.CharField(
        max_length=12, choices=MentorRequestStatus.choices, default=MentorRequestStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    proposed_start = models.DateTimeField(null=True)
    confirmed_at = models.DateTimeField(null=True)
    feedback_ct = models.BinaryField(null=True)
    feedback_published_at = models.DateTimeField(null=True)
    learner_progress_ct = models.BinaryField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=("learner", "mentor"),
                condition=models.Q(
                    status__in=(MentorRequestStatus.PENDING, MentorRequestStatus.ACCEPTED)
                ),
                name="one_open_request_per_academic_mentor",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
