"""Core HTTP surface. This module is the reference pattern: thin view, typed schema, no logic.

Every route needs `consented` auth (the NinjaAPI default) unless it names another, and
`test_default_deny_unit` fails when a new public route is not on its list.
"""

import hmac
from datetime import datetime
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.db import connection
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, field_validator

from config.consent_documents import CONSENT_DOCUMENTS
from core import checkout, reminders, services, session_feedback, zarinpal
from core.auth import bearer, current
from core.crypto import latin_digits, normalise_phone
from core.errors import AccessDeniedError
from core.models import AuthSession, Document, Role

router = Router()


class Health(Schema):
    status: str


class HealthOut(Health):
    test_mode: bool
    mock_staging: bool
    payment_sandbox: bool
    payment_live: bool = False
    payment_live_verification: bool = False


class PhoneIn(Schema):
    phone: str

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalise_phone(value)


class VerifyIn(PhoneIn):
    code: str
    role: Role  # admin only for staging test numbers (SPEC-0003)
    terms_version: str
    privacy_version: str

    @field_validator("code")
    @classmethod
    def _code(cls, value: str) -> str:
        value = latin_digits(value)
        if len(value) != 6 or not value.isascii() or not value.isdigit():
            raise ValueError("code is 6 digits")
        return value


class TokenOut(Schema):
    token: str


class AccountSessionOut(Schema):
    created_at: datetime
    expires_at: datetime
    is_current: bool


class MeOut(Schema):
    id: UUID
    role: str
    phone: str
    name: str  # SPEC-0004: the first name a therapist the client books sees; "" when not set
    has_sandbox_receipts: bool
    has_live_receipts: bool = False
    demo_appointment_checkout: bool = False
    demo_feedback_summary: bool = False


class NameIn(Schema):
    name: str = Field(max_length=40)

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class ConsentIn(Schema):
    document: Document
    version: str


class ConsentOut(Schema):
    document: str
    version: str
    given_at: datetime
    withdrawn_at: datetime | None


class ConsentDocumentOut(Schema):
    document: Document
    version: str
    title: str
    body: str
    required: bool


class AppointmentTimingIn(Schema):
    hours: Literal[2, 24]


class AppointmentTimingOut(Schema):
    hours: int


class AppointmentReminderOut(Schema):
    booking_id: UUID
    starts_at: datetime
    reminds_at: datetime
    joins_at: datetime
    closes_at: datetime


@router.get("/health", response=HealthOut, auth=None, exclude_defaults=True)
def health(request: HttpRequest) -> HealthOut:
    """Liveness and the client-visible staging capabilities."""
    return HealthOut(
        status="ok",
        test_mode=bool(settings.TEST_PHONES),
        mock_staging=settings.MOCK_STAGING,
        payment_sandbox=zarinpal.enabled(),
        payment_live=zarinpal.appointment_mode() == zarinpal.Mode.LIVE,
        payment_live_verification=zarinpal.live_enabled(),
    )


@router.get("/ready", response=Health, auth=None)
def ready(request: HttpRequest) -> Health:
    """Readiness: the database answers. Fails the check when Postgres is unreachable."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Health(status="ready")


def _require_mock_access(request: HttpRequest) -> None:
    if settings.MOCK_STAGING:
        supplied = request.headers.get("X-Ravanyar-Staging-Key", "")
        expected = settings.MOCK_STAGING_GATE_KEY
        if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
            raise AccessDeniedError


@router.post("/auth/code", response={202: Health}, auth=None)
def request_code(request: HttpRequest, payload: PhoneIn) -> Status[Health]:
    _require_mock_access(request)
    services.request_code(payload.phone)
    return Status(202, Health(status="sent"))


@router.get("/auth/consent-documents", response=list[ConsentDocumentOut], auth=None)
def consent_documents(request: HttpRequest, response: HttpResponse) -> list[ConsentDocumentOut]:
    response["Cache-Control"] = "no-store"
    return [
        ConsentDocumentOut(
            document=Document(name),
            version=doc.version,
            title=doc.title,
            body=doc.body,
            required=doc.required,
        )
        for name, doc in CONSENT_DOCUMENTS.items()
    ]


@router.post("/auth/verify", response=TokenOut, auth=None)
def verify_code(request: HttpRequest, payload: VerifyIn) -> TokenOut:
    _require_mock_access(request)
    token = services.verify_code(
        payload.phone, payload.code, payload.role, payload.terms_version, payload.privacy_version
    )
    return TokenOut(token=token)


@router.post("/auth/logout", response={204: None}, auth=bearer)
def logout(request: HttpRequest) -> Status[None]:
    services.logout(current(request))
    return Status(204, None)


@router.post("/auth/logout-others", response={204: None})
def logout_others(request: HttpRequest) -> Status[None]:
    services.logout_other_sessions(current(request))
    return Status(204, None)


@router.get("/me", response=MeOut, exclude_defaults=True)
def me(request: HttpRequest, response: HttpResponse) -> MeOut:
    response["Cache-Control"] = "no-store"
    account = current(request).account
    return MeOut(
        id=account.pk,
        role=account.role,
        phone=services.profile_phone(account),
        name=services.profile_name(account),
        has_sandbox_receipts=checkout.has_receipts(account, zarinpal.Mode.SANDBOX),
        has_live_receipts=checkout.has_receipts(account, zarinpal.Mode.LIVE),
        demo_appointment_checkout=checkout.demo_available(account),
        demo_feedback_summary=session_feedback.demo_summary_available(account),
    )


@router.get("/me/sessions", response=list[AccountSessionOut])
@paginate(PageNumberPagination, page_size=20)
def active_sessions(request: HttpRequest, response: HttpResponse) -> QuerySet[AuthSession]:
    response["Cache-Control"] = "no-store"
    return services.active_sessions(current(request))


@router.put("/me/name", response={204: None})
def set_name(request: HttpRequest, payload: NameIn) -> Status[None]:
    services.set_name(current(request).account, payload.name)
    return Status(204, None)


@router.get("/me/appointment-reminder", response=AppointmentReminderOut | None)
def appointment_reminder(
    request: HttpRequest, response: HttpResponse
) -> reminders.AppointmentReminder | None:
    response["Cache-Control"] = "no-store"
    return reminders.next_in_app(current(request).account)


@router.get("/me/appointment-sms-timing", response=AppointmentTimingOut)
def appointment_timing(request: HttpRequest, response: HttpResponse) -> AppointmentTimingOut:
    response["Cache-Control"] = "no-store"
    return AppointmentTimingOut(hours=reminders.timing(current(request).account))


@router.put("/me/appointment-sms-timing", response={204: None})
def change_appointment_timing(request: HttpRequest, payload: AppointmentTimingIn) -> Status[None]:
    reminders.change_timing(current(request).account, payload.hours)
    return Status(204, None)


@router.delete("/me", response={204: None}, auth=bearer)
def delete_me(request: HttpRequest) -> Status[None]:
    services.delete_account(current(request).account)
    return Status(204, None)


@router.get("/me/consents", response=list[ConsentOut], auth=bearer)
def list_consents(request: HttpRequest, response: HttpResponse) -> list[ConsentOut]:
    response["Cache-Control"] = "no-store"
    consents = services.list_consents(current(request).account)
    return [ConsentOut.model_validate(c, from_attributes=True) for c in consents]


@router.post("/me/consents", response={201: None}, auth=bearer)
def grant_consent(request: HttpRequest, payload: ConsentIn) -> Status[None]:
    services.grant_consent(current(request).account, payload.document, payload.version)
    return Status(201, None)


@router.post("/me/consents/{document}/withdraw", response={204: None}, auth=bearer)
def withdraw_consent(request: HttpRequest, document: Document) -> Status[None]:
    services.withdraw_consent(current(request).account, document)
    return Status(204, None)
