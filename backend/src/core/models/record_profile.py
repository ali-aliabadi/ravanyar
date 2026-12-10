from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class RecordProfileChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(Account, on_delete=models.CASCADE)
    changed_at = models.DateTimeField(auto_now_add=True)
    fields_ct = models.BinaryField()

    class Meta:
        indexes = (
            models.Index(fields=["owner", "-changed_at"], name="profile_change_history_idx"),
        )

    def __str__(self) -> str:
        return str(self.pk)
