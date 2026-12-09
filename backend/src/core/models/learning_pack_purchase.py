from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class PackPurchaseStatus(models.TextChoices):
    PENDING = "pending"
    FAILED = "failed"
    GRANTED = "granted"
    REVIEW = "review"


class LearningPackPurchase(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    client = models.ForeignKey(Account, on_delete=models.CASCADE)
    offer_index = models.CharField(max_length=64)
    offer_ct = models.BinaryField()
    status = models.CharField(
        max_length=12, choices=PackPurchaseStatus.choices, default=PackPurchaseStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True)
    reviewed_at = models.DateTimeField(null=True)
    access_until = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    authority_ct = models.BinaryField(null=True)
    authority_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    reference_ct = models.BinaryField(null=True)
    reference_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001

    class Meta:
        indexes = (models.Index(fields=("client", "offer_index", "status")),)

    def __str__(self) -> str:
        return str(self.pk)
