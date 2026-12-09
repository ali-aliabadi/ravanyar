from uuid import uuid4

from django.db import models

from core.models.booking import Booking


class Exercise(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    payload_ct = models.BinaryField()
    series_index = models.CharField(max_length=64, blank=True, default="")

    def __str__(self) -> str:
        return str(self.pk)
