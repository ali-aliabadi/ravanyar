from uuid import uuid4

from django.db import models

from core.models.booking import Booking


class AssessmentResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT)
    payload_ct = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return str(self.pk)
