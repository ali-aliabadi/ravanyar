from uuid import uuid4

from django.db import models


class AssessmentInstrument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=120)
    edition = models.CharField(max_length=80)
    publisher = models.CharField(max_length=120)
    source_url = models.URLField(max_length=2048)
    reviewed_at = models.DateTimeField()
    withdrawn_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("name", "edition"), name="one_assessment_edition"),
        )

    def __str__(self) -> str:
        return str(self.pk)
