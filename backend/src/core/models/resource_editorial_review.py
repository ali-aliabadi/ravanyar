from django.db import models

from core.models.accounts import Account


class ResourceEditorialReview(models.Model):
    resource_id = models.CharField(max_length=64, primary_key=True)
    catalog_fingerprint = models.CharField(max_length=64)
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.ForeignKey(Account, null=True, on_delete=models.SET_NULL)
    withdrawn_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)
