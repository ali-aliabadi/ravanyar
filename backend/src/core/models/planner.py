from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class PersonalTask(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(Account, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    payload_ct = models.BinaryField()
    day_index = models.CharField(max_length=64, null=True)  # noqa: DJ001
    series_id = models.UUIDField(null=True)

    class Meta:
        indexes = (
            models.Index(fields=["owner", "day_index"]),
            models.Index(fields=["owner", "series_id"]),
        )

    def __str__(self) -> str:
        return str(self.pk)


class PlannerSubscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.OneToOneField(Account, on_delete=models.CASCADE)
    password_index = models.CharField(max_length=64, unique=True)
    version = models.CharField(max_length=32)
    granted_at = models.DateTimeField()

    def __str__(self) -> str:
        return str(self.pk)
