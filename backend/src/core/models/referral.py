from uuid import uuid4

from django.db import models
from django.db.models import Q

from core.models.accounts import Account
from core.models.booking import Booking


class ReferralStatus(models.TextChoices):
    PROPOSED = "proposed"
    SHARED = "shared"
    CLOSED = "closed"
    DECLINED = "declined"


class Referral(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT)
    recipient = models.ForeignKey(Account, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    shared_at = models.DateTimeField(null=True)
    accepted_at = models.DateTimeField(null=True)
    review_completed_at = models.DateTimeField(null=True)
    closed_at = models.DateTimeField(null=True)
    unanswered_expired_at = models.DateTimeField(null=True)
    version = models.CharField(max_length=32, blank=True)
    status = models.CharField(
        max_length=12, choices=ReferralStatus.choices, default=ReferralStatus.PROPOSED
    )
    snapshot_ct = models.BinaryField(null=True)
    question_ct = models.BinaryField(null=True)
    opinion_ct = models.BinaryField(null=True)
    opinion_published_at = models.DateTimeField(null=True)
    opinion_consent_at = models.DateTimeField(null=True)
    opinion_consent_version = models.CharField(max_length=32, blank=True)
    opinion_shared_at = models.DateTimeField(null=True)
    opinion_share_version = models.CharField(max_length=32, blank=True)
    goals_snapshot_ct = models.BinaryField(null=True)
    goals_shared_at = models.DateTimeField(null=True)
    goals_share_version = models.CharField(max_length=32, blank=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["booking", "recipient"],
                condition=Q(status__in=[ReferralStatus.PROPOSED, ReferralStatus.SHARED]),
                name="one_open_referral_per_pair",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        goals_snapshot_ct__isnull=True,
                        goals_shared_at__isnull=True,
                        goals_share_version="",
                    )
                    | (
                        Q(goals_snapshot_ct__isnull=False, goals_shared_at__isnull=False)
                        & ~Q(goals_share_version="")
                    )
                ),
                name="referral_goals_snapshot_requires_consent",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
