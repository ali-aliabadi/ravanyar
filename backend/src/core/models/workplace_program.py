from uuid import uuid4

from django.db import models
from django.db.models import F, Q


class WorkplaceProgram(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    title = models.CharField(max_length=120)
    overview = models.TextField(max_length=1600)
    invite_index = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    retired_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class WorkplaceActivity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    program = models.ForeignKey(WorkplaceProgram, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")), name="workplace_activity_has_duration"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
