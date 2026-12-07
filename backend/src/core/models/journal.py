from typing import ClassVar
from uuid import uuid4

from django.db import models

from core.models.accounts import Account


class JournalEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(Account, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    body_ct = models.BinaryField()

    class Meta:
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["owner", "-created_at", "-id"]),
        ]

    def __str__(self) -> str:
        return str(self.pk)
