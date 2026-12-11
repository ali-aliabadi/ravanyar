from typing import ClassVar
from uuid import uuid4

from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models.accounts import Account
from core.models.booking import Booking


class JournalAudioFormat(models.TextChoices):
    OGG = "audio/ogg"
    WEBM = "audio/webm"


class JournalEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(Account, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    body_ct = models.BinaryField()
    text_revision = models.UUIDField(null=True)
    category_ct = models.BinaryField(null=True)
    category_index = models.CharField(max_length=64, null=True)  # noqa: DJ001
    audio_ct = models.BinaryField(null=True)
    audio_format = models.CharField(max_length=16, choices=JournalAudioFormat.choices, null=True)  # noqa: DJ001

    class Meta:
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["owner", "-created_at", "-id"]),
            models.Index(
                fields=["owner", "category_index", "-created_at", "-id"],
                condition=Q(category_index__isnull=False),
                name="journal_owner_category",
            ),
        ]
        constraints = (
            models.CheckConstraint(
                condition=Q(audio_ct__isnull=True, audio_format__isnull=True)
                | Q(audio_ct__isnull=False, audio_format__isnull=False),
                name="journal_voice_fields_together",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class JournalTranscriptionConsent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE)
    version = models.CharField(max_length=32)
    given_at = models.DateTimeField(default=timezone.now)
    used_at = models.DateTimeField(null=True)
    withdrawn_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class JournalShare(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE)
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT)
    version = models.CharField(max_length=32)
    given_at = models.DateTimeField(default=timezone.now)
    withdrawn_at = models.DateTimeField(null=True)
    expires_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["entry"], condition=Q(withdrawn_at=None), name="one_active_journal_share"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class MoodCheckIn(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(Account, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    day_index = models.CharField(max_length=64)
    label_ct = models.BinaryField()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=["owner", "day_index"], name="one_mood_per_day"),
        )

    def __str__(self) -> str:
        return str(self.pk)
