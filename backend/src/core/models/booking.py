"""Therapist slots and session bookings (SPEC-0004). Persistence only."""

from uuid import uuid4

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from core.models.accounts import Account


class BookingStatus(models.TextChoices):
    BOOKED = "booked"
    CANCELLED = "cancelled"
    MOVED = "moved"  # the client moved it to another slot; a new booking holds that one


class Party(models.TextChoices):
    CLIENT = "client"
    THERAPIST = "therapist"
    SYSTEM = "system"  # account deletion


class Slot(models.Model):
    """One session time a therapist published. Withdrawn, never deleted: bookings point here."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    therapist = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="slots")
    start_at = models.DateTimeField()
    withdrawn_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = (models.Index(fields=["therapist", "start_at"]),)

    def __str__(self) -> str:
        return str(self.pk)


class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT, related_name="bookings")
    client = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(
        max_length=16, choices=BookingStatus.choices, default=BookingStatus.BOOKED
    )
    cancelled_by = models.CharField(max_length=16, choices=Party.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True)
    reminded_at = models.DateTimeField(null=True)

    class Meta:
        # The double-booking guarantee: Postgres holds it, not a check-then-insert.
        constraints = (
            models.UniqueConstraint(
                fields=["slot"],
                condition=Q(status="booked"),
                name="one_active_booking_per_slot",
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class SessionAttendance(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, primary_key=True)
    result_ct = models.BinaryField()

    def __str__(self) -> str:
        return str(self.pk)


class AppointmentTechnicalReport(models.Model):
    REVIEW_VERSION = "technical-review-draft-1"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    reporter = models.ForeignKey(Account, on_delete=models.CASCADE)
    category_ct = models.BinaryField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    review_version = models.CharField(max_length=32, blank=True, default="")
    review_id = models.UUIDField(unique=True, null=True)
    shared_at = models.DateTimeField(null=True)
    reviewed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["booking", "reporter"], name="one_technical_report_per_participant"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class SessionAiConsent(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT)
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    version = models.CharField(max_length=32)
    given_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["booking", "account", "version"], name="one_ai_grant_per_version"
            ),
        )

    def __str__(self) -> str:
        return str(self.pk)


class NoteStatus(models.TextChoices):
    LISTENING = "listening"  # the assistant is in the call
    DRAFTED = "drafted"  # an AI draft waits for the therapist
    CONFIRMED = "confirmed"  # the therapist confirmed it; the client sees it
    DISCARDED = "discarded"  # empty marker so the assistant does not restart this session


class SessionNote(models.Model):
    """SPEC-0005: one session's transcript and summary, sealed under the client's data key."""

    booking = models.OneToOneField(
        Booking, on_delete=models.PROTECT, primary_key=True, related_name="note"
    )
    # One sealed piece per five minutes of one speaker, so appending never decrypts the rest.
    transcript_ct = ArrayField(models.BinaryField(), default=list)
    summary_ct = models.BinaryField(null=True)
    draft_follow_up_ct = models.BinaryField(null=True)
    follow_up_ct = models.BinaryField(null=True)
    treatment_plan_ct = models.BinaryField(null=True)
    themes_ct = models.BinaryField(null=True)
    demo = models.BooleanField(default=False)
    status = models.CharField(
        max_length=16, choices=NoteStatus.choices, default=NoteStatus.LISTENING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    drafted_at = models.DateTimeField(null=True)
    confirmed_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class SessionNoteChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    note = models.ForeignKey(SessionNote, on_delete=models.CASCADE, related_name="changes")
    previous_at = models.DateTimeField()
    changed_at = models.DateTimeField()

    def __str__(self) -> str:
        return str(self.pk)
