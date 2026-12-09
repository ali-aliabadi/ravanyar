from uuid import uuid4

from django.db import models

from core import zarinpal
from core.models.accounts import Account
from core.models.booking import Booking, Slot


class CheckoutStatus(models.TextChoices):
    PENDING = "pending"
    FAILED = "failed"
    BOOKED = "booked"
    REVIEW = "review"


class Checkout(models.Model):
    REFUND_REVIEW_VERSION = "refund-review-draft-1"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    client = models.ForeignKey(Account, on_delete=models.PROTECT)
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT)
    amount = models.PositiveBigIntegerField()
    gateway_mode = models.CharField(
        max_length=8,
        choices=[(mode.value, mode.name.title()) for mode in zarinpal.Mode],
        default=zarinpal.Mode.SANDBOX,
    )
    gateway_account_index = models.CharField(max_length=64, blank=True, default="")
    expires_at = models.DateTimeField()
    status = models.CharField(
        max_length=12, choices=CheckoutStatus.choices, default=CheckoutStatus.PENDING
    )
    authority_ct = models.BinaryField(null=True)
    authority_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    reference_ct = models.BinaryField(null=True)
    reference_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True)
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+", null=True)
    refund_requested_at = models.DateTimeField(null=True)
    refund_review_version = models.CharField(max_length=32, blank=True, default="")

    class Meta:
        indexes = (models.Index(fields=["slot", "status", "expires_at"]),)
        constraints = (
            models.CheckConstraint(
                condition=models.Q(gateway_mode=zarinpal.Mode.SANDBOX, gateway_account_index="")
                | (models.Q(gateway_mode=zarinpal.Mode.LIVE) & ~models.Q(gateway_account_index="")),
                name="checkout_environment_requires_gateway_account",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
