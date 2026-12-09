from uuid import uuid4

from django.db import models


class SellerKind(models.TextChoices):
    PUBLISHER = "publisher"
    EDUCATOR = "educator"
    CLINIC = "clinic"
    VENDOR = "vendor"


class CatalogSeller(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=100)
    description = models.TextField(max_length=1600)
    kind = models.CharField(max_length=12, choices=SellerKind.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True)
    demo_order_count = models.PositiveBigIntegerField(default=0)
    demo_order_total_rial = models.PositiveBigIntegerField(default=0)

    def __str__(self) -> str:
        return str(self.pk)
