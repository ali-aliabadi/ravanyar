"""Session reminders (SPEC-0004), sent by `manage.py send_reminders` on a loop.

Same path as the sign-in code: Kavenegar for real numbers; a staging test number gets no SMS
and a log line instead (SPEC-0002). The SMS carries a weekday and a time, nothing else.
"""

import logging
from datetime import datetime, timedelta
from datetime import timezone as tz
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from core import sms
from core.access import authorize, read_phone
from core.errors import SmsUnavailableError
from core.models import Account, Booking, BookingStatus, Consent, Document, Purpose, Role

AHEAD = timedelta(hours=24)
# shortcut: fixed offset, the slim image has no tz database; Iran has no DST since 2022.
TEHRAN = tz(timedelta(hours=3, minutes=30))
WEEKDAYS = ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنج‌شنبه", "جمعه", "شنبه", "یکشنبه")  # Monday first
log = logging.getLogger(__name__)


def _due(now: datetime) -> QuerySet[Booking]:
    return Booking.objects.filter(
        status=BookingStatus.BOOKED,
        reminded_at=None,
        slot__start_at__gt=now,
        slot__start_at__lte=now + AHEAD,
        client__phone_ct__isnull=False,
        client__is_active=True,
    )


def _grants() -> QuerySet[Consent]:
    return Consent.objects.filter(
        document=Document.APPOINTMENT_SMS,
        version=settings.OPTIONAL_CONSENTS[Document.APPOINTMENT_SMS],
        withdrawn_at=None,
    )


@transaction.atomic
def _send_one(booking_id: UUID, client_id: UUID) -> bool:
    client = (
        Account.objects.select_for_update()
        .filter(pk=client_id, role=Role.CLIENT, is_active=True)
        .first()
    )
    if client is None or not _grants().filter(account=client).exists():
        return False
    now = timezone.now()
    booking = (
        _due(now)
        .select_for_update(of=("self",))
        .select_related("slot")
        .filter(pk=booking_id, client=client)
        .first()
    )
    if booking is None:
        return False
    phone = None
    if not settings.MOCK_STAGING:
        phone = read_phone(authorize(client, client, Purpose.REMINDER), client)
    start = booking.slot.start_at.astimezone(TEHRAN)
    if phone is None or phone in settings.TEST_PHONES:
        log.warning("staging test reminder, no SMS booking=%s", booking.pk)
    else:
        try:
            sms.send_reminder(phone, WEEKDAYS[start.weekday()], start.strftime("%H:%M"))
        except SmsUnavailableError:
            return False
    booking.reminded_at = now
    booking.save(update_fields=["reminded_at"])
    return True


def send_due() -> int:
    """Remind clients who opted in and whose session starts within a day."""
    due = _due(timezone.now()).filter(Exists(_grants().filter(account=OuterRef("client_id"))))
    return sum(_send_one(identity, owner) for identity, owner in due.values_list("pk", "client_id"))
