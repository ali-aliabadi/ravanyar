from django.db import models


class VideoRoom(models.Model):
    """An opaque LiveKit name and its server-side closure schedule."""

    id = models.UUIDField(primary_key=True, editable=False)
    closes_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, db_index=True)

    class Meta:
        indexes = (
            models.Index(
                fields=["closes_at"],
                condition=models.Q(closed_at__isnull=True),
                name="video_rooms_due",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
