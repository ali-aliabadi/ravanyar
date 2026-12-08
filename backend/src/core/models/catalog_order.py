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
