from uuid import uuid4

from django.db import models


class LearningPack(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=1600)
    instructor = models.CharField(max_length=100)
    outline = models.TextField(max_length=2000)
    lesson_text = models.TextField(max_length=12000)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)
