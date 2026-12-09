from uuid import uuid4

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q

from core import zarinpal
from core.models.accounts import Account
from core.models.checkout import CheckoutStatus

DISCUSSION_CLEARED = {
    "discussion_topic_ct": None,
    "discussion_topic_index": "",
    "discussion_version": "",
    "discussion_shared_at": None,
}


class Delivery(models.TextChoices):
    ONLINE = "online"
    IN_PERSON = "in_person"
    HYBRID = "hybrid"


class WorkshopAudience(models.TextChoices):
    GENERAL = "general"
    COUPLES = "couples"
    CAREGIVERS = "caregivers"
    PROFESSIONALS = "professionals"


class StudyCase(models.TextChoices):
    NEW_JOB = "new-job"
    STUDENT_GROUP = "student-group"


class WorkshopReading(models.TextChoices):
    REPRODUCIBILITY = "reproducibility"
    MANY_LABS_2 = "many-labs-2"
    PREREGISTRATION = "preregistration"


class Workshop(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organizer = models.ForeignKey(Account, on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=2000)
    objectives = ArrayField(models.CharField(max_length=180), default=list, size=6)
    delivery = models.CharField(max_length=12, choices=Delivery.choices)
    audience = models.CharField(
        max_length=16, choices=WorkshopAudience.choices, default=WorkshopAudience.GENERAL
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    capacity = models.PositiveIntegerField()
    group_size = models.PositiveSmallIntegerField(null=True)
    price_rial = models.PositiveBigIntegerField(null=True)
    published_at = models.DateTimeField(null=True)
    broadcast_id = models.UUIDField(null=True)
    broadcast_started_at = models.DateTimeField(null=True)
    broadcast_finished_at = models.DateTimeField(null=True)
    broadcast_version = models.CharField(max_length=32, blank=True, default="")
    instructions_ct = models.BinaryField(null=True)
    handout_ct = models.BinaryField(null=True)
    handout_due_on = models.DateField(null=True)
    usefulness_tally_ct = models.BinaryField(null=True)
    discussion_recap_ct = models.BinaryField(null=True)
    breakout_ct = models.BinaryField(null=True)
    breakout_round_ends_at = models.DateTimeField(null=True)
    study_case = models.CharField(max_length=16, choices=StudyCase.choices, blank=True, default="")
    research_reading = models.CharField(
        max_length=16, choices=WorkshopReading.choices, blank=True, default=""
    )
    agenda = models.JSONField(default=list)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at"), capacity__gte=1, capacity__lte=10000),
                name="workshop_valid_time_capacity",
            ),
            models.CheckConstraint(
                condition=Q(group_size__isnull=True)
                | (Q(group_size__gte=2, group_size__lte=8) & Q(group_size__lte=F("capacity"))),
                name="workshop_valid_group_size",
            ),
            models.CheckConstraint(
                condition=(
                    Q(price_rial__isnull=True) | Q(price_rial__gte=1000, price_rial__lte=10**12)
                ),
                name="workshop_valid_price",
            ),
            models.CheckConstraint(
                condition=Q(objectives__len__lte=6), name="workshop_objectives_limit"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class WorkshopRegistration(models.Model):
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT, related_name="registrations")
    client = models.ForeignKey(Account, on_delete=models.PROTECT)
    registered_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True)
    attended_at = models.DateTimeField(null=True)
    code_ct = models.BinaryField(null=True)
    code_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    feedback_ct = models.BinaryField(null=True)
    participation_version = models.CharField(max_length=32, blank=True)
    participation_at = models.DateTimeField(null=True)
    completed_handout = models.CharField(max_length=64, blank=True, default="")
    group_number = models.PositiveSmallIntegerField(null=True)
    roster_name_ct = models.BinaryField(null=True)
    roster_version = models.CharField(max_length=32, default="", blank=True)
    roster_shared_at = models.DateTimeField(null=True)
    discussion_topic_ct = models.BinaryField(null=True)
    discussion_topic_index = models.CharField(max_length=64, blank=True, default="")
    discussion_version = models.CharField(max_length=32, blank=True, default="")
    discussion_shared_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["workshop", "client"], name="one_workshop_seat_per_client"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class WorkshopUsefulnessReceipt(models.Model):
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE)
    receipt_index = models.CharField(max_length=64, unique=True)
    version = models.CharField(max_length=32)

    def __str__(self) -> str:
        return str(self.pk)


class WorkshopTurn(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    registration = models.OneToOneField(WorkshopRegistration, on_delete=models.CASCADE)
    requested_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True)
    version = models.CharField(max_length=32)

    def __str__(self) -> str:
        return str(self.pk)


class WorkshopCheckout(models.Model):
    REFUND_REVIEW_VERSION = "workshop-refund-review-1"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    client = models.ForeignKey(Account, on_delete=models.CASCADE)
    workshop = models.ForeignKey(Workshop, on_delete=models.SET_NULL, null=True)
    publication = models.DateTimeField()
    participation_version = models.CharField(max_length=32)
    participation_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    gateway_mode = models.CharField(
        max_length=8,
        choices=[(mode.value, mode.name.title()) for mode in zarinpal.Mode],
        default=zarinpal.Mode.SANDBOX,
    )
    gateway_account_index = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=12, choices=CheckoutStatus.choices, default=CheckoutStatus.PENDING
    )
    demo = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True)
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+", null=True)
    seat_cancelled_at = models.DateTimeField(null=True)
    refund_requested_at = models.DateTimeField(null=True)
    refund_review_version = models.CharField(max_length=32, blank=True, default="")
    amount_ct = models.BinaryField()
    authority_ct = models.BinaryField(null=True)
    reference_ct = models.BinaryField(null=True)
    reference_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001

    class Meta:
        indexes = (models.Index(fields=["workshop", "publication", "status", "expires_at"]),)
        constraints = (
            models.CheckConstraint(
                condition=Q(gateway_mode=zarinpal.Mode.SANDBOX, gateway_account_index="")
                | (Q(gateway_mode=zarinpal.Mode.LIVE) & ~Q(gateway_account_index="")),
                name="workshop_environment_requires_gateway_account",
            ),
            models.CheckConstraint(
                condition=Q(demo=False)
                | Q(
                    gateway_mode=zarinpal.Mode.SANDBOX,
                    gateway_account_index="",
                    status=CheckoutStatus.BOOKED,
                    authority_ct__isnull=True,
                    reference_ct__isnull=True,
                    reference_index__isnull=True,
                    verified_at__isnull=False,
                ),
                name="workshop_demo_receipt_has_no_gateway_data",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)
