from uuid import uuid4

from django.db import models
from django.db.models import F, Q


class WorkplaceProgram(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    title = models.CharField(max_length=120)
    overview = models.TextField(max_length=1600)
    offers_private_consultation = models.BooleanField(default=False)
    invite_index = models.CharField(max_length=64, unique=True)
    invite_ends_on = models.DateField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    retired_at = models.DateTimeField(null=True)
    feedback_key_ct = models.BinaryField(null=True)
    feedback_tally_ct = models.BinaryField(null=True)
    feedback_version = models.CharField(max_length=32, default="", blank=True)
    needs_key_ct = models.BinaryField(null=True)
    needs_tally_ct = models.BinaryField(null=True)
    needs_version = models.CharField(max_length=32, default="", blank=True)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=Q(feedback_key_ct__isnull=True, feedback_tally_ct__isnull=True)
                | Q(feedback_key_ct__isnull=False, feedback_tally_ct__isnull=False),
                name="workplace_feedback_key_matches_tally",
            ),
            models.CheckConstraint(
                condition=Q(needs_key_ct__isnull=True, needs_tally_ct__isnull=True)
                | Q(needs_key_ct__isnull=False, needs_tally_ct__isnull=False),
                name="workplace_needs_key_matches_tally",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class WorkplaceActivity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    program = models.ForeignKey(WorkplaceProgram, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")), name="workplace_activity_has_duration"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class WorkplaceFeedbackReceipt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    program = models.ForeignKey(WorkplaceProgram, on_delete=models.CASCADE)
    receipt_index = models.CharField(max_length=64, unique=True)

    def __str__(self) -> str:
        return str(self.pk)
