from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AppointmentTechnicalReport, Booking, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"


def test_technical_reports_are_scoped_to_the_reporter_and_erasable(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 923, timedelta(minutes=5))
    outsider = sign_in(make_phone(925))
    path = f"/api/bookings/{identity}/technical-report"
    app = Client()
    assert get(path, client).json()["category"] is None
    assert get(path, outsider).status_code == 404
    assert app.put(path, {"category": "free text"}, JSON, **bearer(client)).status_code == 422
    assert app.put(path, {"category": "audio"}, JSON, **bearer(outsider)).status_code == 404
    assert app.put(path, {"category": "audio"}, JSON, **bearer(client)).status_code == 204
    first = get(path, client)
    assert first["Cache-Control"] == "no-store" and first.json()["category"] == "audio"
    assert get(path, therapist).json()["category"] is None
    assert app.put(path, {"category": "video"}, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json()["submitted_at"] == first.json()["submitted_at"]
    stored = AppointmentTechnicalReport.objects.get()
    assert b"video" not in bytes(stored.category_ct)
    assert app.delete(path, **bearer(therapist)).status_code == 204
    assert get(path, client).json()["category"] == "video"
    assert app.put(path, {"category": "connection"}, JSON, **bearer(therapist)).status_code == 204
    assert get(path, therapist).json()["category"] == "connection"
    assert app.delete(path, **bearer(client)).status_code == 204
    assert get(path, client).json()["category"] is None
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not AppointmentTechnicalReport.objects.exists()


def test_technical_report_window_is_enforced(sign_in: Callable[..., str]) -> None:
    _, client, identity = session(sign_in, 926, timedelta(minutes=11))
    path = f"/api/bookings/{identity}/technical-report"
    app = Client()
    assert app.put(path, {"category": "connection"}, JSON, **bearer(client)).status_code == 409
    slot = Booking.objects.get(pk=identity).slot_id
    Slot.objects.filter(pk=slot).update(start_at=timezone.now() - timedelta(days=31))
    assert app.put(path, {"category": "connection"}, JSON, **bearer(client)).status_code == 409
