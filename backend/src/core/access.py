"""The one place that decides whether an actor may read a person's data (SPEC-0001).

Every decision writes an access-log row. Decrypting needs the Grant that `authorize` returns,
so a read that skipped the check fails instead of passing quietly. Later specs add their
rules to `authorize` and nowhere else.
"""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from django.db.models import F, Q, QuerySet
from django.utils import timezone

from core import zarinpal
from core.crypto import aad, decrypt, encrypt, unwrap
from core.errors import AccessDeniedError
from core.models import (
    AccessLog,
    Account,
    AppointmentTechnicalReport,
    Booking,
    BookingStatus,
    CatalogOrderSandboxPayment,
    Checkout,
    CheckoutStatus,
    Decision,
    Exercise,
    JournalShare,
    LearningPackPurchase,
    MentorRequest,
    NoteStatus,
    OrderPaymentStatus,
    PackPurchaseStatus,
    Purpose,
    Referral,
    ReferralStatus,
    Review,
    Role,
    SessionFeedback,
    SessionNote,
    WorkshopCheckout,
    WorkshopRegistration,
)
from core.planner_dates import history_bounds

JOURNAL_SHARE_VERSION = "journal-share-draft-1"
JOURNAL_VOICE_SHARE_VERSION = "journal-voice-share-1"
REFERRAL_VERSION = "referral-draft-1"
SECOND_OPINION_VERSION = "second-opinion-draft-1"
SECOND_OPINION_QUESTION_VERSION = "opinion-question-draft-1"
SECOND_OPINION_VERSIONS = (SECOND_OPINION_VERSION, SECOND_OPINION_QUESTION_VERSION)
WRITTEN_OPINION_VERSION = "written-opinion-draft-1"
OPINION_SHARE_VERSION = "share-written-opinion-draft-1"
SESSION_FEEDBACK_SHARE_VERSION = "session-feedback-share-draft-1"
WORKSHOP_ROSTER_VERSION = "workshop-roster-draft-1"
VISIBLE_CLINICAL_READS = (
    Purpose.SESSION_NOTE,
    Purpose.SESSION_ATTENDANCE,
    Purpose.SHARED_SESSION_FEEDBACK,
    Purpose.EXERCISE,
    Purpose.JOURNAL_SHARE,
    Purpose.REFERRAL,
    Purpose.CARE_GOAL,
    Purpose.ASSESSMENT,
    Purpose.WRITTEN_OPINION,
)
type HistoryDays = Literal[7, 30, 90]


@dataclass(frozen=True)
class Grant:
    actor_id: UUID
    subject_id: UUID
    purpose: Purpose
    resource: UUID | None = None


def unexpired_journal_grants() -> QuerySet[JournalShare]:
    return JournalShare.objects.filter(withdrawn_at=None).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    )


def open_journal_shares() -> QuerySet[JournalShare]:
    return (
        unexpired_journal_grants()
        .filter(
            booking__slot__therapist__is_active=True,
            booking__slot__therapist__role=Role.THERAPIST,
            booking__slot__therapist__therapist_profile__status=Review.APPROVED,
            booking__status=BookingStatus.BOOKED,
            entry__owner=F("booking__client_id"),
            entry__owner__is_active=True,
        )
        .filter(
            Q(entry__audio_format=None, version=JOURNAL_SHARE_VERSION)
            | Q(
                entry__audio_format__isnull=False,
                expires_at__isnull=False,
                version=JOURNAL_VOICE_SHARE_VERSION,
            )
        )
    )


def active_journal_shares(therapist: Account) -> QuerySet[JournalShare]:
    return open_journal_shares().filter(booking__slot__therapist=therapist)


def open_referrals() -> QuerySet[Referral]:
    return Referral.objects.filter(
        Q(version=REFERRAL_VERSION, question_ct__isnull=True, snapshot_ct__isnull=False)
        | Q(version=SECOND_OPINION_VERSION, question_ct__isnull=False, snapshot_ct__isnull=False)
        | Q(
            version=SECOND_OPINION_QUESTION_VERSION,
            question_ct__isnull=False,
            snapshot_ct__isnull=True,
        ),
        recipient__role=Role.THERAPIST,
        recipient__is_active=True,
        recipient__therapist_profile__status=Review.APPROVED,
        booking__client__is_active=True,
        status=ReferralStatus.SHARED,
        expires_at__gt=timezone.now(),
    )


def active_referrals(therapist: Account) -> QuerySet[Referral]:
    return open_referrals().filter(recipient=therapist)


def open_opinion_shares() -> QuerySet[Referral]:
    return Referral.objects.filter(
        booking__slot__therapist__is_active=True,
        booking__slot__therapist__role=Role.THERAPIST,
        booking__slot__therapist__therapist_profile__status=Review.APPROVED,
        booking__client__is_active=True,
        status=ReferralStatus.SHARED,
        version__in=SECOND_OPINION_VERSIONS,
        accepted_at__isnull=False,
        expires_at__gt=timezone.now(),
        opinion_consent_version=WRITTEN_OPINION_VERSION,
        opinion_consent_at__isnull=False,
        opinion_share_version=OPINION_SHARE_VERSION,
        opinion_shared_at__isnull=False,
        opinion_published_at__isnull=False,
        opinion_ct__isnull=False,
    )


def active_opinion_shares(therapist: Account) -> QuerySet[Referral]:
    return open_opinion_shares().filter(booking__slot__therapist=therapist)


def open_session_feedback_shares() -> QuerySet[SessionFeedback]:
    return SessionFeedback.objects.filter(
        booking__slot__therapist__is_active=True,
        booking__slot__therapist__role=Role.THERAPIST,
        booking__slot__therapist__therapist_profile__status=Review.APPROVED,
        booking__client__is_active=True,
        booking__status=BookingStatus.BOOKED,
        share_version=SESSION_FEEDBACK_SHARE_VERSION,
        shared_at__isnull=False,
        share_withdrawn_at=None,
    )


def shared_session_feedback(therapist: Account) -> QuerySet[SessionFeedback]:
    return open_session_feedback_shares().filter(booking__slot__therapist=therapist)


def _published_workshop_seats(client: Account) -> QuerySet[WorkshopRegistration]:
    return WorkshopRegistration.objects.filter(
        client=client,
        client__role=Role.CLIENT,
        client__is_active=True,
        cancelled_at=None,
        workshop__published_at__isnull=False,
        workshop__organizer__is_active=True,
        workshop__organizer__therapist_profile__status=Review.APPROVED,
    )


def active_workshop_seats(client: Account) -> QuerySet[WorkshopRegistration]:
    return _published_workshop_seats(client).filter(workshop__end_at__gt=timezone.now())


def consented_workshop_roster(organizer: Account) -> QuerySet[WorkshopRegistration]:
    return WorkshopRegistration.objects.filter(
        client__is_active=True,
        client__role=Role.CLIENT,
        cancelled_at=None,
        roster_name_ct__isnull=False,
        roster_shared_at__isnull=False,
        roster_version=WORKSHOP_ROSTER_VERSION,
        workshop__organizer=organizer,
        workshop__organizer__is_active=True,
        workshop__organizer__role=Role.THERAPIST,
        workshop__organizer__therapist_profile__status=Review.APPROVED,
        workshop__published_at__isnull=False,
        workshop__end_at__gt=timezone.now(),
    )


def breakout_workshop_seats(client: Account) -> QuerySet[WorkshopRegistration]:
    return active_workshop_seats(client).filter(
        group_number__isnull=False,
        workshop__group_size__isnull=False,
        workshop__organizer__role=Role.THERAPIST,
    )


def handout_workshop_seats(client: Account) -> QuerySet[WorkshopRegistration]:
    return _published_workshop_seats(client).filter(
        Q(workshop__end_at__gt=timezone.now()) | Q(attended_at__isnull=False),
        workshop__organizer__role=Role.THERAPIST,
    )


def cancelled_paid_appointments() -> QuerySet[Checkout]:
    return Checkout.objects.filter(
        gateway_mode=zarinpal.Mode.LIVE,
        status=CheckoutStatus.BOOKED,
        booking__status=BookingStatus.CANCELLED,
        reference_ct__isnull=False,
        verified_at__isnull=False,
        client__is_active=True,
        client__wrapped_key__isnull=False,
    )


def refund_review_cases() -> QuerySet[Checkout]:
    return cancelled_paid_appointments().filter(
        refund_requested_at__isnull=False, refund_review_version=Checkout.REFUND_REVIEW_VERSION
    )


def live_reconciliation_cases() -> QuerySet[Checkout]:
    return Checkout.objects.filter(
        Q(status=CheckoutStatus.REVIEW, booking__isnull=True) | Q(pk__in=refund_review_cases()),
        gateway_mode=zarinpal.Mode.LIVE,
        reference_ct__isnull=False,
        verified_at__isnull=False,
        reviewed_at__isnull=True,
        client__is_active=True,
        client__wrapped_key__isnull=False,
    )


def live_pack_reconciliation_cases() -> QuerySet[LearningPackPurchase]:
    return LearningPackPurchase.objects.filter(
        gateway_mode=zarinpal.Mode.LIVE,
        status=PackPurchaseStatus.REVIEW,
        reference_ct__isnull=False,
        verified_at__isnull=False,
        reviewed_at__isnull=True,
        client__is_active=True,
        client__wrapped_key__isnull=False,
    )


def cancelled_paid_workshop_seats() -> QuerySet[WorkshopCheckout]:
    return WorkshopCheckout.objects.filter(
        gateway_mode=zarinpal.Mode.LIVE,
        status=CheckoutStatus.BOOKED,
        seat_cancelled_at__isnull=False,
        reference_ct__isnull=False,
        verified_at__isnull=False,
        client__is_active=True,
        client__wrapped_key__isnull=False,
    )


def workshop_refund_review_cases() -> QuerySet[WorkshopCheckout]:
    return cancelled_paid_workshop_seats().filter(
        refund_requested_at__isnull=False,
        refund_review_version=WorkshopCheckout.REFUND_REVIEW_VERSION,
    )


def live_workshop_reconciliation_cases() -> QuerySet[WorkshopCheckout]:
    return WorkshopCheckout.objects.filter(
        Q(status=CheckoutStatus.REVIEW) | Q(pk__in=workshop_refund_review_cases()),
        gateway_mode=zarinpal.Mode.LIVE,
        reference_ct__isnull=False,
        verified_at__isnull=False,
        reviewed_at__isnull=True,
        client__is_active=True,
        client__wrapped_key__isnull=False,
    )


def live_marketplace_reconciliation_cases() -> QuerySet[CatalogOrderSandboxPayment]:
    return CatalogOrderSandboxPayment.objects.filter(
        status=OrderPaymentStatus.REVIEW,
        gateway_mode=zarinpal.Mode.LIVE,
        reference_ct__isnull=False,
        verified_at__isnull=False,
        reviewed_at__isnull=True,
        draft__client__is_active=True,
        draft__client__wrapped_key__isnull=False,
    )


def _allowed(actor: Account, subject: Account, purpose: Purpose, resource: UUID | None) -> bool:
    if purpose == Purpose.PAYMENT_RECONCILIATION:
        return (
            actor.role == Role.ADMIN
            and actor.is_active
            and resource is not None
            and live_reconciliation_cases().filter(pk=resource, client=subject).exists()
        )
    if purpose == Purpose.LEARNING_PAYMENT_RECONCILIATION:
        return (
            actor.role == Role.ADMIN
            and actor.is_active
            and resource is not None
            and live_pack_reconciliation_cases().filter(pk=resource, client=subject).exists()
        )
    if purpose == Purpose.WORKSHOP_PAYMENT_RECONCILIATION:
        return (
            actor.role == Role.ADMIN
            and actor.is_active
            and resource is not None
            and live_workshop_reconciliation_cases().filter(pk=resource, client=subject).exists()
        )
    if purpose == Purpose.MARKETPLACE_PAYMENT_RECONCILE:
        return (
            actor.role == Role.ADMIN
            and actor.is_active
            and resource is not None
            and live_marketplace_reconciliation_cases()
            .filter(pk=resource, draft__client=subject)
            .exists()
        )
    if purpose == Purpose.APPOINTMENT_SUPPORT and actor.pk != subject.pk:
        return (
            actor.role == Role.ADMIN
            and resource is not None
            and AppointmentTechnicalReport.objects.filter(
                pk=resource,
                reporter=subject,
                reporter__is_active=True,
                shared_at__isnull=False,
                reviewed_at__isnull=True,
                review_version=AppointmentTechnicalReport.REVIEW_VERSION,
            ).exists()
        )
    if purpose == Purpose.SHARED_SESSION_FEEDBACK:
        return (
            resource is not None
            and shared_session_feedback(actor).filter(pk=resource, booking__client=subject).exists()
        )
    if purpose == Purpose.REFERRAL:
        return resource is not None and (
            actor.pk == subject.pk
            or active_referrals(actor).filter(pk=resource, booking__client=subject).exists()
        )
    if purpose == Purpose.WRITTEN_OPINION:
        return resource is not None and (
            actor.pk == subject.pk
            or active_opinion_shares(actor).filter(pk=resource, booking__client=subject).exists()
        )
    if purpose == Purpose.JOURNAL_SHARE:
        return (
            resource is not None
            and active_journal_shares(actor)
            .filter(entry_id=resource, entry__owner=subject)
            .exists()
        )
    if purpose in (
        Purpose.MARKETPLACE_CART,
        Purpose.MARKETPLACE_PREFERENCES,
        Purpose.MARKETPLACE_ORDER,
        Purpose.WORKSHOP_DISCUSSION,
    ):
        return actor.pk == subject.pk and actor.role == Role.CLIENT
    if purpose in (Purpose.CENTRE_TRAINING, Purpose.SERVICE_SHORTLIST):
        return actor.pk == subject.pk and actor.role in (Role.CLIENT, Role.THERAPIST)
    if actor.pk == subject.pk:
        return True
    if purpose == Purpose.MENTOR_FEEDBACK:
        return (
            actor.role == Role.THERAPIST
            and resource is not None
            and MentorRequest.objects.filter(
                pk=resource,
                learner=subject,
                learner__is_active=True,
                mentor=actor,
                mentor__is_active=True,
                mentor__therapist_profile__status=Review.APPROVED,
            ).exists()
        )
    if purpose == Purpose.CREDENTIALS:  # SPEC-0003: an admin reviews a therapist's documents
        return actor.role == Role.ADMIN and subject.role == Role.THERAPIST
    if purpose == Purpose.BOOKING:  # SPEC-0004: only while the client is booked with them
        return (
            actor.role == Role.THERAPIST
            and Booking.objects.filter(
                client=subject, slot__therapist=actor, status=BookingStatus.BOOKED
            ).exists()
        )
    if purpose in (Purpose.CARE_GOAL, Purpose.ASSESSMENT, Purpose.SESSION_ATTENDANCE):
        return (
            resource is not None
            and actor.role == Role.THERAPIST
            and Booking.objects.filter(
                pk=resource,
                client=subject,
                client__is_active=True,
                slot__therapist=actor,
                slot__therapist__is_active=True,
                slot__therapist__therapist_profile__status=Review.APPROVED,
                status=BookingStatus.BOOKED,
            ).exists()
        )
    if purpose == Purpose.WORKSHOP_INSTRUCTIONS:
        return (
            resource is not None
            and active_workshop_seats(actor)
            .filter(workshop_id=resource, workshop__organizer=subject)
            .exists()
        )
    if purpose == Purpose.WORKSHOP_ROSTER:
        return (
            resource is not None
            and consented_workshop_roster(actor)
            .filter(workshop_id=resource, client=subject)
            .exists()
        )
    if purpose == Purpose.WORKSHOP_HANDOUT:
        return (
            resource is not None
            and handout_workshop_seats(actor)
            .filter(workshop_id=resource, workshop__organizer=subject)
            .exists()
        )
    if purpose == Purpose.WORKSHOP_BREAKOUT:
        return (
            resource is not None
            and breakout_workshop_seats(actor)
            .filter(workshop_id=resource, workshop__organizer=subject)
            .exists()
        )
    if purpose == Purpose.SESSION_NOTE:  # SPEC-0005: notes of sessions on their own slots
        records = SessionNote.objects.filter(
            booking__client=subject, booking__slot__therapist=actor
        )
        if resource is not None:
            records = records.filter(
                pk=resource,
                status=NoteStatus.CONFIRMED,
                booking__client__is_active=True,
                booking__slot__therapist__is_active=True,
                booking__slot__therapist__therapist_profile__status=Review.APPROVED,
            )
        return actor.role == Role.THERAPIST and records.exists()
    if purpose == Purpose.EXERCISE:
        return (
            actor.role == Role.THERAPIST
            and Exercise.objects.filter(
                booking__client=subject, booking__slot__therapist=actor
            ).exists()
        )
    return False


def authorize(
    actor: Account, subject: Account, purpose: Purpose, *, resource: UUID | None = None
) -> Grant:
    allowed = _allowed(actor, subject, purpose, resource)
    AccessLog.objects.create(
        actor=actor,
        subject=subject,
        purpose=purpose,
        decision=Decision.ALLOWED if allowed else Decision.DENIED,
    )
    if not allowed:
        raise AccessDeniedError
    return Grant(actor.pk, subject.pk, purpose, resource)


def own_clinical_history(
    client: Account, purpose: Purpose | None = None, *, days: HistoryDays | None = None
) -> QuerySet[AccessLog]:
    if client.role != Role.CLIENT:
        raise AccessDeniedError
    history = (
        AccessLog.objects.filter(
            subject=client,
            actor__role=Role.THERAPIST,
            purpose__in=VISIBLE_CLINICAL_READS,
            decision=Decision.ALLOWED,
        )
        .select_related("actor__therapist_profile")
        .only(
            "at",
            "purpose",
            "actor__is_active",
            "actor__therapist_profile__status",
            "actor__therapist_profile__display_name",
        )
        .order_by("-at", "-id")
    )
    if purpose is not None:
        history = history.filter(purpose=purpose)
    if days is not None:
        start, end = history_bounds(days)
        history = history.filter(at__gte=start, at__lt=end)
    return history


def read_phone(grant: Grant, account: Account) -> str:
    if grant.subject_id != account.pk or account.wrapped_key is None or account.phone_ct is None:
        raise AccessDeniedError
    key = unwrap(account.pk, bytes(account.wrapped_key))
    return decrypt(key, aad("core_account", "phone", account.pk), bytes(account.phone_ct)).decode()


def seal(owner: Account, location: bytes, plaintext: bytes) -> bytes:
    """Encrypt under the owner's data key. Writing needs no Grant; the caller checked the role."""
    if owner.wrapped_key is None:
        raise AccessDeniedError
    return encrypt(unwrap(owner.pk, bytes(owner.wrapped_key)), location, plaintext)


def unseal(grant: Grant, owner: Account, location: bytes, blob: bytes) -> bytes:
    if grant.subject_id != owner.pk or owner.wrapped_key is None:
        raise AccessDeniedError
    return decrypt(unwrap(owner.pk, bytes(owner.wrapped_key)), location, blob)


def name_location(account: Account) -> bytes:
    return aad("core_account", "name", account.pk)


def read_name(actor: Account, account: Account, purpose: Purpose) -> str:
    """SPEC-0004: a client's optional first name. Not set reads as "" and logs nothing."""
    if account.name_ct is None:
        return ""
    grant = authorize(actor, account, purpose)
    return unseal(grant, account, name_location(account), bytes(account.name_ct)).decode()
