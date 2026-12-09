from uuid import uuid4

from django.db import models

from core import zarinpal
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
    gateway_mode = models.CharField(
        max_length=8,
        choices=[(mode.value, mode.name.title()) for mode in zarinpal.Mode],
        default=zarinpal.Mode.SANDBOX,
    )
    gateway_account_index = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=12, choices=PackPurchaseStatus.choices, default=PackPurchaseStatus.PENDING
    )
    demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True)
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+", null=True)
    access_until = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    authority_ct = models.BinaryField(null=True)
    authority_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    reference_ct = models.BinaryField(null=True)
    reference_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001

    class Meta:
        indexes = (models.Index(fields=("client", "offer_index", "status")),)
        constraints = (
            models.CheckConstraint(
                condition=models.Q(gateway_mode=zarinpal.Mode.SANDBOX, gateway_account_index="")
                | (models.Q(gateway_mode=zarinpal.Mode.LIVE) & ~models.Q(gateway_account_index="")),
                name="learning_pack_environment_requires_gateway_account",
            ),
            models.CheckConstraint(
                condition=models.Q(demo=False)
                | models.Q(
                    gateway_mode=zarinpal.Mode.SANDBOX,
                    gateway_account_index="",
                    status=PackPurchaseStatus.GRANTED,
                    authority_ct__isnull=True,
                    authority_index__isnull=True,
                    reference_ct__isnull=True,
                    reference_index__isnull=True,
                    verified_at__isnull=False,
                    access_until__isnull=False,
                ),
                name="learning_pack_demo_receipt_has_no_gateway_data",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
