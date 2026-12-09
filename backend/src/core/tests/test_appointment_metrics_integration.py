from collections.abc import Callable
from datetime import date, time

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from core import appointment_metrics
from core.access import seal
from core.crypto import aad, blind_index
from core.models import Account, Booking, BookingStatus, SessionAttendance, Slot
from core.planner_dates import at_tehran_time
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/admin/appointment-metrics"
FIRST = date(2026, 11, 1)
LAST = date(2026, 11, 30)


@pytest.fixture
def staff(sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch) -> tuple[str, Account]:
    token = sign_in(make_phone(7370))
    Account.objects.filter(phone_index=blind_index(make_phone(7370))).update(role="admin")
    sign_in(make_phone(7371), role="therapist")
    clinician = Account.objects.get(phone_index=blind_index(make_phone(7371)))
    monkeypatch.setattr(appointment_metrics, "tehran_today", lambda: date(2026, 12, 10))
    return token, clinician


def make_appointment(
    clinician: Account,
    client: Account,
    day: date = FIRST,
    at: time = time.min,
    status: BookingStatus = BookingStatus.BOOKED,
) -> Booking:
    slot = Slot.objects.create(therapist=clinician, start_at=at_tehran_time(day, at))
    return Booking.objects.create(client=client, slot=slot, status=status)


def clients(sign_in: Callable[..., str], count: int) -> list[Account]:
    numbers = [make_phone(7380 + i) for i in range(count)]
    for phone in numbers:
        sign_in(phone)
    return list(Account.objects.filter(phone_index__in=[blind_index(phone) for phone in numbers]))


def test_report_suppresses_small_client_populations_even_with_many_rows(
    sign_in: Callable[..., str], staff: tuple[str, Account]
) -> None:
    token, clinician = staff
    client_token = sign_in(make_phone(7372))
    assert Client().get(PATH).status_code == 401
    assert get(PATH, client_token).status_code == 403
    subjects = clients(sign_in, 5)
    for client in subjects[:4]:
        for _ in range(5):
            make_appointment(clinician, client)
    assert get(PATH, token).json() == {
        "first_day": str(FIRST),
        "last_day": str(LAST),
        "appointments": None,
        "cancellation_percent": None,
        "attendance_record_percent": None,
    }
    make_appointment(clinician, subjects[4], status=BookingStatus.CANCELLED)
    visible = get(PATH, token).json()
    assert visible["appointments"] == 21
    assert visible["cancellation_percent"] is None
    assert visible["attendance_record_percent"] is None


def test_report_buckets_in_tehran_and_reads_attendance_record_presence_only(
    sign_in: Callable[..., str], staff: tuple[str, Account]
) -> None:
    token, clinician = staff
    subjects = clients(sign_in, 16)
    for client in subjects[:5]:
        make_appointment(clinician, client, FIRST, status=BookingStatus.CANCELLED)
    for client in subjects[5:15]:
        booking = make_appointment(clinician, client, LAST, time(23, 59))
        if client in subjects[5:10]:
            location = aad("core_sessionattendance", "result", booking.pk)
            SessionAttendance.objects.create(
                booking=booking, result_ct=seal(client, location, b"{}")
            )
    for day in (date(2026, 10, 31), date(2026, 12, 1)):
        make_appointment(clinician, subjects[0], day, time.min, status=BookingStatus.CANCELLED)
    make_appointment(clinician, subjects[0], FIRST, status=BookingStatus.MOVED)
    make_appointment(clinician, subjects[15], LAST)
    Account.objects.filter(pk=subjects[15].pk).update(is_active=False)
    with CaptureQueriesContext(connection) as queries:
        response = get(PATH, token)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response.json() == {
        "first_day": str(FIRST),
        "last_day": str(LAST),
        "appointments": 15,
        "cancellation_percent": 33,
        "attendance_record_percent": 50,
    }
    assert all("result_ct" not in query["sql"] for query in queries.captured_queries)
