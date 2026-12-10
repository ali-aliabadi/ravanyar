"""Sign-in, sessions, consent and account deletion (SPEC-0001). Views call one function each."""

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Case, QuerySet, Value, When
from django.utils import timezone

from core import (
    appointment_payment_reviews,
    appointment_support,
    assessments,
    booking,
    care_goals,
    editorial_resources,
    exercises,
    journal,
    learning_packs,
    marketplace,
    marketplace_orders,
    mentoring_requests,
    notes,
    planner,
    record_profile,
    referrals,
    session_attendance,
    session_consent,
    session_feedback,
    sms,
    verification,
    workshop_usefulness,
    workshops,
)
from core.access import authorize, name_location, read_name, read_phone, seal
from core.crypto import aad, blind_index, encrypt, new_data_key, wrap
from core.errors import (
    AccessDeniedError,
    CodeRejectedError,
    IncompleteError,
    OutdatedVersionError,
    RateLimitedError,
    SmsUnavailableError,
)
from core.models import Account, AuthSession, Consent, Document, Purpose, Role, SignInCode

CODE_TTL = timedelta(minutes=2)
CODE_PURGE_AFTER = timedelta(hours=24)
MAX_ATTEMPTS = 5
RESEND_AFTER = timedelta(seconds=60)
CODES_PER_HOUR = 5
SESSION_TTL = timedelta(days=30)
log = logging.getLogger(__name__)


def _code_hash(phone_index: str, code: str) -> str:
    purpose = "mock-code" if settings.MOCK_STAGING else "code"
    return blind_index(f"{purpose}:{phone_index}:{code}")


def token_hash(token: str) -> str:
    """256 random bits: an unkeyed hash is enough, unlike a phone number's."""
    scoped_token = f"mock:{token}" if settings.MOCK_STAGING else token
    return hashlib.sha256(scoped_token.encode()).hexdigest()


def request_code(phone: str) -> None:
    """Same outcome whether or not an account exists, so the response enumerates nobody."""
    now = timezone.now()
    # ponytail: purge rides on traffic, so a quiet day keeps rows longer; cron if that matters.
    SignInCode.objects.filter(created_at__lt=now - CODE_PURGE_AFTER).delete()
    index = blind_index(phone)
    recent = SignInCode.objects.filter(phone_index=index, created_at__gte=now - timedelta(hours=1))
    # ponytail: count-then-insert, two concurrent requests can both pass; lock if abused.
    if recent.count() >= CODES_PER_HOUR or recent.filter(created_at__gte=now - RESEND_AFTER):
        raise RateLimitedError
    test = phone in settings.TEST_PHONES
    if settings.MOCK_STAGING:
        code = phone[-6:]
    else:
        code = settings.TEST_CODE if test else f"{secrets.randbelow(10**6):06d}"
    row = SignInCode.objects.create(
        phone_index=index, code_hash=_code_hash(index, code), expires_at=now + CODE_TTL
    )
    if settings.MOCK_STAGING or test:
        log.warning("staging test sign-in code issued")
        return
    try:
        sms.send_code(phone, code)
    except SmsUnavailableError:
        row.delete()
        raise


def verify_code(phone: str, code: str, role: Role, terms: str, privacy: str) -> str:
    """Check the latest code; on success create the account if new, record consent, return a
    session token. A wrong guess is counted even though the request fails."""
    if role == Role.ADMIN and phone not in settings.TEST_PHONES:
        raise IncompleteError  # admins are granted (grant_admin), except staging test numbers
    current = settings.CONSENT_VERSIONS
    if (terms, privacy) != (current[Document.TERMS], current[Document.PRIVACY]):
        raise OutdatedVersionError
    now = timezone.now()
    index = blind_index(phone)
    token = None
    with transaction.atomic():
        challenge = (
            SignInCode.objects.select_for_update()
            .filter(phone_index=index, used_at=None)
            .order_by("-created_at")
            .first()
        )
        if challenge is None or challenge.expires_at <= now or challenge.attempts >= MAX_ATTEMPTS:
            raise CodeRejectedError
        account = Account.objects.filter(phone_index=index).first()
        admin = role == Role.ADMIN or (account and account.role == Role.ADMIN)
        if settings.MOCK_STAGING and admin:
            # Privileged sign-in still needs the operator code, including returning admins.
            admin_code = phone in settings.TEST_PHONES and hmac.compare_digest(
                code, settings.TEST_CODE
            )
            code = phone[-6:] if admin_code else ""
        if hmac.compare_digest(challenge.code_hash, _code_hash(index, code)):
            challenge.used_at = now
            account = account or _create(phone, role)
            grant_consent(account, Document.TERMS, terms)
            grant_consent(account, Document.PRIVACY, privacy)
            token = _new_session(account)
            if settings.MOCK_STAGING or phone in settings.TEST_PHONES:
                log.warning("staging test sign-in account=%s", account.pk)
        else:
            challenge.attempts += 1
        challenge.save(update_fields=["used_at", "attempts"])
    if token is None:
        raise CodeRejectedError
    return token


def _create(phone: str, role: Role) -> Account:
    account = Account(role=role, phone_index=blind_index(phone))
    data_key = new_data_key()
    account.wrapped_key = wrap(account.pk, data_key)
    account.phone_ct = encrypt(data_key, aad("core_account", "phone", account.pk), phone.encode())
    account.set_unusable_password()
    account.save()
    return account


def _new_session(account: Account) -> str:
    token = secrets.token_urlsafe(32)
    AuthSession.objects.create(
        token_hash=token_hash(token), account=account, expires_at=timezone.now() + SESSION_TTL
    )
    return token


def logout(session: AuthSession) -> None:
    session.revoked_at = timezone.now()
    session.save(update_fields=["revoked_at"])


def _valid_sessions(session: AuthSession, now: datetime) -> QuerySet[AuthSession]:
    return AuthSession.objects.filter(
        account_id=session.account_id, revoked_at=None, expires_at__gt=now
    )


def active_sessions(session: AuthSession) -> QuerySet[AuthSession]:
    return (
        _valid_sessions(session, timezone.now())
        .only("created_at", "expires_at")
        .annotate(is_current=Case(When(pk=session.pk, then=Value(True)), default=Value(False)))
        .order_by("-is_current", "-created_at", "-pk")
    )


@transaction.atomic
def logout_other_sessions(session: AuthSession) -> None:
    owner = Account.objects.select_for_update().filter(pk=session.account_id, is_active=True)
    if not owner.exists():
        raise AccessDeniedError
    now = timezone.now()
    active = _valid_sessions(session, now)
    if not active.select_for_update().filter(pk=session.pk).exists():
        raise AccessDeniedError
    active.exclude(pk=session.pk).update(revoked_at=now)


def profile_phone(account: Account) -> str:
    return read_phone(authorize(account, account, Purpose.PROFILE), account)


def profile_name(account: Account) -> str:
    return read_name(account, account, Purpose.PROFILE)


def set_name(account: Account, name: str) -> None:
    """SPEC-0004: the first name a client shows the therapist they book. Empty clears it."""
    account.name_ct = seal(account, name_location(account), name.encode()) if name else None
    account.save(update_fields=["name_ct"])


def delete_account(account: Account) -> None:
    """Crypto-shred: without the wrapped key every ciphertext of this person is noise."""
    now = timezone.now()
    with transaction.atomic():
        if account.phone_index:
            SignInCode.objects.filter(phone_index=account.phone_index).delete()
        Account.objects.filter(pk=account.pk).update(
            wrapped_key=None,
            phone_ct=None,
            name_ct=None,
            explore_topics_ct=None,
            explore_dismissals_ct=None,
            reading_progress_ct=None,
            academic_study_ct=None,
            record_profile_ct=None,
            trusted_contact_ct=None,
            marketplace_cart_ct=None,
            marketplace_sponsor_topic_ct=None,
            centre_training_ct=None,
            service_shortlist_ct=None,
            planner_reminder_ct=None,
            appointment_sms_hours=24,
            phone_index=None,
            is_active=False,
            deleted_at=now,
        )
        AuthSession.objects.filter(account=account, revoked_at=None).update(revoked_at=now)
        verification.forget(account)
        booking.forget(account)
        appointment_payment_reviews.forget(account)
        appointment_support.forget(account)
        notes.forget(account)
        session_consent.forget(account)
        session_attendance.forget(account)
        session_feedback.forget(account)
        journal.forget(account)
        exercises.forget(account)
        care_goals.forget(account)
        assessments.forget(account)
        planner.forget(account)
        record_profile.forget_history(account)
        referrals.forget(account)
        workshop_usefulness.forget(account)
        workshops.forget(account)
        learning_packs.forget(account)
        marketplace.forget(account)
        marketplace_orders.forget(account)
        mentoring_requests.forget(account)
        editorial_resources.forget(account)


def has_current_consent(account: Account) -> bool:
    active = Consent.objects.filter(account=account, withdrawn_at=None)
    given = set(active.values_list("document", "version"))
    return all(pair in given for pair in settings.CONSENT_VERSIONS.items())


def list_consents(account: Account) -> QuerySet[Consent]:
    authorize(account, account, Purpose.CONSENTS)
    return Consent.objects.filter(account=account).order_by("given_at", "id")


@transaction.atomic
def grant_consent(account: Account, document: Document, version: str) -> None:
    current = settings.CONSENT_VERSIONS | settings.OPTIONAL_CONSENTS
    if current.get(document) != version:
        raise OutdatedVersionError
    if document == Document.APPOINTMENT_SMS:
        verification.require_role(account, Role.CLIENT)
        if not Account.objects.select_for_update().filter(pk=account.pk, is_active=True).first():
            raise AccessDeniedError
    active = Consent.objects.filter(account=account, document=document, withdrawn_at=None)
    if not active.filter(version=version).exists():
        active.update(withdrawn_at=timezone.now())  # an older version is superseded
        Consent.objects.create(account=account, document=document, version=version)


def withdraw_consent(account: Account, document: Document) -> None:
    with transaction.atomic():
        required = document in settings.CONSENT_VERSIONS
        if required or document in (Document.SESSION_AI, Document.APPOINTMENT_SMS):
            Account.objects.select_for_update().get(pk=account.pk)
        Consent.objects.filter(account=account, document=document, withdrawn_at=None).update(
            withdrawn_at=timezone.now()
        )
        if document == Document.SESSION_AI:  # SPEC-0005: stop, and drop what nobody confirmed
            session_consent.withdraw_for_account(account)
            notes.drop_unconfirmed(account)
        if required:
            planner.forget_subscription(account)
