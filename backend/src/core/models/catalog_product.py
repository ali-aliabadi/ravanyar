from uuid import uuid4

from django.db import models

from core.models.accounts import Account
from core.models.catalog_seller import CatalogSeller


class ProductKind(models.TextChoices):
    BOOK = "book"
    COURSE = "course"
    TOOL = "tool"
    LEGAL = "legal"
    FINANCIAL = "financial"
    PRACTICE = "practice"
    FAMILY = "family"
    INSURANCE = "insurance"
    ROOM = "room"
    OPPORTUNITY = "opportunity"


class ServiceMode(models.TextChoices):
    UNSPECIFIED = ""
    ONLINE = "online"
    IN_PERSON = "in_person"
    BOTH = "both"


class SponsorTopic(models.TextChoices):
    NONE = ""
    PARENTING = "parenting"
    COMMUNICATION = "communication"
    EDUCATION = "education"
    WORK = "work"


class SalePermissionBasis(models.TextChoices):
    PUBLISHER_TERMS = "publisher_terms"
    DISTRIBUTOR_TERMS = "distributor_terms"


class CatalogProduct(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=1600)
    seller_name = models.CharField(max_length=80)
    kind = models.CharField(max_length=12, choices=ProductKind.choices)
    price_rial = models.PositiveBigIntegerField(null=True)
    sponsored = models.BooleanField(default=False)
    sponsor_topic = models.CharField(max_length=16, choices=SponsorTopic, blank=True, default="")
    provider_url = models.URLField(max_length=2048, blank=True)
    service_mode = models.CharField(
        max_length=9, choices=ServiceMode.choices, blank=True, default=""
    )
    service_area = models.CharField(max_length=100, blank=True, default="")
    provider_reviewed_at = models.DateTimeField(null=True)
    provider_review_source = models.CharField(max_length=12, blank=True, default="")
    provider_credential_checked_at = models.DateTimeField(null=True)
    provider_credential_checked_by = models.ForeignKey(
        Account, on_delete=models.SET_NULL, related_name="+", null=True
    )
    quality_reviewed_at = models.DateTimeField(null=True)
    sale_permission_reviewed_at = models.DateTimeField(null=True)
    sale_permission_basis = models.CharField(
        max_length=20, choices=SalePermissionBasis, blank=True, default=""
    )
    sale_permission_source = models.URLField(max_length=2048, blank=True, default="")
    seller_profile = models.ForeignKey(
        CatalogSeller, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(sponsor_topic="")
                | models.Q(
                    sponsored=True,
                    kind__in=(ProductKind.BOOK, ProductKind.COURSE, ProductKind.TOOL),
                ),
                name="marketplace_topic_requires_sponsored_product",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class ProviderListingReport(models.Model):
    listing = models.ForeignKey(
        CatalogProduct, related_name="provider_reports", on_delete=models.CASCADE
    )
    reporter = models.ForeignKey(Account, on_delete=models.CASCADE)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=("listing", "reporter"), name="one_flag_per_provider_listing"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
