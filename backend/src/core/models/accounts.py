"""Accounts, sign-in, consent, access log (SPEC-0001). No plaintext identifiers (ADR 0004)."""

from uuid import uuid4

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models


class Role(models.TextChoices):
    CLIENT = "client"
    THERAPIST = "therapist"
    ADMIN = "admin"


class Account(AbstractBaseUser):
    """A person. Deletion shreds the key and nulls the fields; the row stays as a tombstone."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    role = models.CharField(max_length=16, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    # Phone under the account's data key; the data key under the master key.
    phone_ct = models.BinaryField(null=True)
    # NULL rather than "" so any number of deleted accounts fit under the unique constraint.
    phone_index = models.CharField(max_length=64, unique=True, null=True)  # noqa: DJ001
    wrapped_key = models.BinaryField(null=True)
    # SPEC-0004: an optional first name a client shows the therapist they book; data key.
    name_ct = models.BinaryField(null=True)
    explore_topics_ct = models.BinaryField(null=True)
    explore_dismissals_ct = models.BinaryField(null=True)
    reading_progress_ct = models.BinaryField(null=True)
    academic_study_ct = models.BinaryField(null=True)
    record_profile_ct = models.BinaryField(null=True)
    trusted_contact_ct = models.BinaryField(null=True)
    marketplace_cart_ct = models.BinaryField(null=True)
    marketplace_sponsor_topic_ct = models.BinaryField(null=True)
    centre_training_ct = models.BinaryField(null=True)
    service_shortlist_ct = models.BinaryField(null=True)
    planner_reminder_ct = models.BinaryField(null=True)
    appointment_sms_hours = models.PositiveSmallIntegerField(
        default=24, choices=((2, "2"), (24, "24"))
    )
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True)

    USERNAME_FIELD = "id"


class SignInCode(models.Model):
    phone_index = models.CharField(max_length=64, db_index=True)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class AuthSession(models.Model):
    token_hash = models.CharField(max_length=64, unique=True)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="sessions")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class Document(models.TextChoices):
    TERMS = "terms"
    PRIVACY = "privacy"
    SESSION_AI = "session_ai"  # SPEC-0005: optional; the session's speech to Gemini for a summary
    APPOINTMENT_SMS = "appointment_sms"


class Consent(models.Model):
    """One grant. Withdrawal sets withdrawn_at; granting again adds a new row."""

    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="consents")
    document = models.CharField(max_length=32, choices=Document.choices)
    version = models.CharField(max_length=32)
    given_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class Purpose(models.TextChoices):
    PROFILE = "profile"
    CONSENTS = "consents"
    CREDENTIALS = "credentials"
    BOOKING = "booking"  # SPEC-0004: a therapist reads the first name of a client booked with them
    PAYMENT_RECONCILIATION = "payment_reconciliation"
    APPOINTMENT_SUPPORT = "appointment_support"
    MENTOR_FEEDBACK = "mentor_feedback"
    LEARNING_PURCHASE = "learning_purchase"
    LEARNING_PAYMENT_RECONCILIATION = "learning_payment_reconciliation"
    MARKETPLACE_CART = "marketplace_cart"
    MARKETPLACE_PREFERENCES = "marketplace_preferences"
    MARKETPLACE_ORDER = "marketplace_order"
    MARKETPLACE_PAYMENT_RECONCILE = "marketplace_payment_reconcile"
    CENTRE_TRAINING = "centre_training"
    SERVICE_SHORTLIST = "service_shortlist"
    REMINDER = "reminder"  # SPEC-0004: the phone is read to send a session reminder
    SESSION_NOTE = "session_note"  # SPEC-0005: a therapist reads a session's transcript or draft
    JOURNAL = "journal"
    JOURNAL_SHARE = "journal_share"
    EXERCISE = "exercise"
    EXPLORE = "explore"
    PLANNER = "planner"
    RECORD_PROFILE = "record_profile"
    RECORD_TIMELINE = "record_timeline"
    TRUSTED_CONTACT = "trusted_contact"
    CARE_GOAL = "care_goal"
    ASSESSMENT = "assessment"
    WORKSHOP_INSTRUCTIONS = "workshop_instructions"
    WORKSHOP_HANDOUT = "workshop_handout"
    WORKSHOP_BREAKOUT = "workshop_breakout"
    WORKSHOP_ROSTER = "workshop_roster"
    WORKSHOP_ATTENDANCE = "workshop_attendance"
    WORKSHOP_FEEDBACK = "workshop_feedback"
    WORKSHOP_CHECKOUT = "workshop_checkout"
    WORKSHOP_PAYMENT_RECONCILIATION = "workshop_payment_reconciliation"
    WORKSHOP_DISCUSSION = "workshop_discussion"
    SESSION_FEEDBACK = "session_feedback"
    SHARED_SESSION_FEEDBACK = "shared_session_feedback"
    SESSION_ATTENDANCE = "session_attendance"
    REFERRAL = "referral"
    WRITTEN_OPINION = "written_opinion"


class Decision(models.TextChoices):
    ALLOWED = "allowed"
    DENIED = "denied"


class AccessLog(models.Model):
    """Append-only: a trigger in migration 0002 rejects UPDATE, DELETE and TRUNCATE."""

    actor = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+")
    subject = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+")
    purpose = models.CharField(max_length=32, choices=Purpose.choices)
    decision = models.CharField(max_length=8, choices=Decision.choices)
    at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return str(self.pk)
