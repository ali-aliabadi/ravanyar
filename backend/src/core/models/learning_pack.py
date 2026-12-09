from typing import ClassVar
from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class PackReviewStatus(models.TextChoices):
    PENDING = "pending"
    APPROVED = "approved"
    CHANGES = "changes"
    STALE = "stale"


class PackReviewIssue(models.TextChoices):
    SOURCES = "sources"
    OBJECTIVES = "objectives"
    WORDING = "wording"
    RIGHTS = "rights"


class PackAudio(models.TextChoices):
    NONE = ""
    LISTENING_CUES = "listening-cues-v1"
    LISTENING_PAUSES = "listening-pauses-v1"


class PackVideo(models.TextChoices):
    NONE = ""
    VISUAL_CUES = "visual-cues-v1"


class PackArtsTopic(models.TextChoices):
    NONE = ""
    RELATIONSHIPS = "relationships"
    GRIEF = "grief"
    EMOTION = "emotion"
    SETBACKS = "setbacks"
    IDENTITY = "identity"


class LearningPack(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=1600)
    instructor = models.CharField(max_length=100)
    outline = models.TextField(max_length=2000)
    objectives = models.JSONField(default=list, blank=True)
    lesson_text = models.TextField(max_length=12000)
    worksheet_text = models.TextField(max_length=6000, blank=True, default="")
    worksheet_download_allowed = models.BooleanField(default=False)
    audio_id = models.CharField(max_length=32, choices=PackAudio, blank=True, default="")
    video_id = models.CharField(max_length=32, choices=PackVideo, blank=True, default="")
    arts_topic = models.CharField(max_length=16, choices=PackArtsTopic, blank=True, default="")
    source_id = models.CharField(max_length=48, blank=True, default="")
    rights_basis = models.CharField(max_length=10, blank=True, default="")
    free_access = models.BooleanField(default=False)
    free_access_days = models.PositiveSmallIntegerField(null=True)
    price_rial = models.PositiveBigIntegerField(null=True)
    paid_access_days = models.PositiveSmallIntegerField(null=True)
    demo_activation_count = models.PositiveBigIntegerField(default=0)
    demo_activation_subtotal_rial = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True)
    edition = models.PositiveIntegerField(default=0)
    reviewer = models.ForeignKey(Account, on_delete=models.SET_NULL, null=True, related_name="+")
    review_revision = models.CharField(max_length=64, blank=True, default="")
    review_status = models.CharField(
        max_length=8, choices=PackReviewStatus.choices, blank=True, default=""
    )
    review_issue = models.CharField(
        max_length=10, choices=PackReviewIssue.choices, blank=True, default=""
    )
    reviewed_at = models.DateTimeField(null=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(free_access_days__isnull=True)
                | models.Q(free_access=True, free_access_days__gte=1, free_access_days__lte=365),
                name="learning_pack_duration_requires_free_access",
            ),
            models.CheckConstraint(
                condition=models.Q(price_rial__isnull=True, paid_access_days__isnull=True)
                | models.Q(
                    free_access=False,
                    price_rial__isnull=False,
                    price_rial__gt=0,
                    paid_access_days__isnull=False,
                    paid_access_days__gte=1,
                    paid_access_days__lte=365,
                ),
                name="learning_pack_paid_offer_has_price_and_term",
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class LearningPackAccess(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    pack_index = models.CharField(max_length=64)
    completed_edition = models.PositiveIntegerField(null=True)
    expires_at = models.DateTimeField(null=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("account", "pack_index"), name="learning_pack_one_access_per_account"
            )
        ]

    def __str__(self) -> str:
        return str(self.pk)


class LearningPackEdition(models.Model):
    pack = models.ForeignKey(LearningPack, on_delete=models.CASCADE)
    number = models.PositiveIntegerField()
    published_at = models.DateTimeField()
    rights_basis = models.CharField(max_length=10, blank=True, default="")
    objectives = models.JSONField(default=list, blank=True)
    reviewed_at = models.DateTimeField(null=True)
    price_rial = models.PositiveBigIntegerField(null=True)
    paid_access_days = models.PositiveSmallIntegerField(null=True)
    lesson_title = models.CharField(max_length=120, blank=True, default="")
    lesson_snapshot = models.TextField(max_length=12000, blank=True, default="")
    worksheet_snapshot = models.TextField(max_length=6000, blank=True, default="")
    worksheet_download_allowed = models.BooleanField(default=False)
    audio_id = models.CharField(max_length=32, choices=PackAudio, blank=True, default="")
    video_id = models.CharField(max_length=32, choices=PackVideo, blank=True, default="")
    arts_topic = models.CharField(max_length=16, choices=PackArtsTopic, blank=True, default="")
    source_id = models.CharField(max_length=48, blank=True, default="")
    feedback_tally_ct = models.BinaryField(null=True)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=("pack", "number"), name="unique_pack_publication_edition"
            )
        ]

    def __str__(self) -> str:
        return str(self.pk)


class LearningPackFeedbackReceipt(models.Model):
    edition = models.ForeignKey(LearningPackEdition, on_delete=models.CASCADE)
    receipt_index = models.CharField(max_length=64, unique=True)
    version = models.CharField(max_length=32)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return str(self.pk)
