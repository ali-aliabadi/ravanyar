from uuid import uuid4

from django.db import models

from core.models.booking import Booking


class CareGoal(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    payload_ct = models.BinaryField()

    def __str__(self) -> str:
        return str(self.pk)


class CareGoalStateEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    goal = models.ForeignKey(CareGoal, on_delete=models.CASCADE)
    occurred_at = models.DateTimeField(auto_now_add=True)
    state_ct = models.BinaryField()

    def __str__(self) -> str:
        return str(self.pk)
