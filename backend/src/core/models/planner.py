from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class PersonalTask(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(Account, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    payload_ct = models.BinaryField()
    day_index = models.CharField(max_length=64, null=True)  # noqa: DJ001

    class Meta:
        indexes = (models.Index(fields=["owner", "day_index"]),)

    def __str__(self) -> str:
        return str(self.pk)
