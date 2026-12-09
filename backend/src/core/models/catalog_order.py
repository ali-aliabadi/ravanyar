from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class CatalogOrderDraft(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    client = models.ForeignKey(Account, on_delete=models.PROTECT)
    quote_index = models.CharField(max_length=64)
    snapshot_ct = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["client", "quote_index"], name="one_draft_per_cart_quote"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class OrderPaymentStatus(models.TextChoices):
    PENDING = "pending"
    FAILED = "failed"
    VERIFIED = "verified"
    REVIEW = "review"


class CatalogOrderSandboxPayment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    draft = models.OneToOneField(CatalogOrderDraft, on_delete=models.CASCADE)
    status = models.CharField(
        max_length=12, choices=OrderPaymentStatus.choices, default=OrderPaymentStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True)
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.ForeignKey(Account, null=True, on_delete=models.SET_NULL)
    dispatched_at = models.DateTimeField(null=True)
    delivered_at = models.DateTimeField(null=True)
    cancelled_at = models.DateTimeField(null=True)
    gateway_mode = models.CharField(max_length=8, default="sandbox")
    gateway_account_index = models.CharField(max_length=64, blank=True, default="")
    demo = models.BooleanField(default=False)
    demo_seller_totals_ct = models.BinaryField(null=True)
    authority_ct = models.BinaryField(null=True)
    authority_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    reference_ct = models.BinaryField(null=True)
    reference_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(demo=False)
                | models.Q(
                    gateway_mode="sandbox",
                    gateway_account_index="",
                    status=OrderPaymentStatus.VERIFIED,
                    verified_at__isnull=False,
                    authority_ct__isnull=True,
                    authority_index__isnull=True,
                    reference_ct__isnull=True,
                    reference_index__isnull=True,
                ),
                name="marketplace_demo_receipt_has_no_gateway_data",
            ),
            models.CheckConstraint(
                condition=models.Q(delivered_at__isnull=True)
                | models.Q(
                    dispatched_at__isnull=False, delivered_at__gte=models.F("dispatched_at")
                ),
                name="marketplace_delivery_follows_dispatch",
            ),
            models.CheckConstraint(
                condition=models.Q(cancelled_at__isnull=True)
                | models.Q(demo=True, dispatched_at__isnull=True, delivered_at__isnull=True),
                name="marketplace_cancel_only_undispatched_demo_order",
            ),
            models.CheckConstraint(
                condition=models.Q(demo=True) | models.Q(demo_seller_totals_ct__isnull=True),
                name="marketplace_attribution_requires_demo_order",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
