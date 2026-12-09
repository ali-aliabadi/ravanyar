from uuid import uuid4

from django.db import models


class AssessmentPurpose(models.TextChoices):
    UNSPECIFIED = "unspecified"
    PERSONALITY = "personality"
    INTERESTS = "interests"
    SKILLS = "skills"
    APTITUDE = "aptitude"
    OTHER = "other"


class AssessmentAgeGroup(models.TextChoices):
    UNSPECIFIED = "unspecified"
    CHILDREN = "children"
    ADOLESCENTS = "adolescents"
    ADULTS = "adults"


class AssessmentUsageScope(models.TextChoices):
    REFERENCE_ONLY = "reference_only"
    PUBLISHER_FORM = "publisher_form"
    APP_ADMINISTRATION = "app_administration"


class AssessmentInstrument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=120)
    edition = models.CharField(max_length=80)
    publisher = models.CharField(max_length=120)
    source_url = models.URLField(max_length=2048)
    evidence_url = models.URLField(max_length=2048, blank=True, default="")
    evidence_population = models.CharField(max_length=240, blank=True, default="")
    interpretation = models.CharField(max_length=500, blank=True, default="")
    usage_scope = models.CharField(
        max_length=20, choices=AssessmentUsageScope, blank=True, default=""
    )
    usage_terms_url = models.URLField(max_length=2048, blank=True, default="")
    purpose = models.CharField(
        max_length=16, choices=AssessmentPurpose, default=AssessmentPurpose.UNSPECIFIED
    )
    age_group = models.CharField(
        max_length=16, choices=AssessmentAgeGroup, default=AssessmentAgeGroup.UNSPECIFIED
    )
    reviewed_at = models.DateTimeField()
    withdrawn_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("name", "edition"), name="one_assessment_edition"),
        )

    def __str__(self) -> str:
        return str(self.pk)
