from django.db import models

from core.models.booking import Booking


class SessionFeedback(models.Model):
    booking = models.OneToOneField(Booking, primary_key=True, on_delete=models.PROTECT)
    score_ct = models.BinaryField()

    def __str__(self) -> str:
        return str(self.pk)
