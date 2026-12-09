from django.db import models

from core.models.booking import Booking


class SessionFeedback(models.Model):
    booking = models.OneToOneField(Booking, primary_key=True, on_delete=models.PROTECT)
    score_ct = models.BinaryField()
    share_version = models.CharField(max_length=32, blank=True, default="")
    shared_at = models.DateTimeField(null=True)
    share_withdrawn_at = models.DateTimeField(null=True)
    acknowledged_at = models.DateTimeField(null=True)
    reply_ct = models.BinaryField(null=True)

    def __str__(self) -> str:
        return str(self.pk)
