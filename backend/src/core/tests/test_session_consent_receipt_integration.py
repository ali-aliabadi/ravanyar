from collections.abc import Callable
from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import Booking, BookingStatus, SessionAiConsent
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_session_summary_receipts_are_private_and_survive_closure(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 1270, timedelta(days=-1))
    outsider = sign_in(make_phone(1272))
    path = f"/api/bookings/{identity}/ai-consent/history"
    booking = Booking.objects.get(pk=identity)
    old = SessionAiConsent.objects.create(
        booking=booking, account=booking.client, version="demo-ai-1", withdrawn_at=timezone.now()
    )
    SessionAiConsent.objects.filter(pk=old.pk).update(given_at=timezone.now() - timedelta(days=2))
    SessionAiConsent.objects.create(booking=booking, account=booking.client, version="demo-ai-2")
    assert get(path, therapist).json() == []
    SessionAiConsent.objects.create(
        booking=booking, account=booking.slot.therapist, version="demo-therapist-1"
    )
    assert get(path, outsider).status_code == 404
    Booking.objects.filter(pk=identity).update(status=BookingStatus.CANCELLED)
    response = get(path, client)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    latest, prior = response.json()
    assert set(latest) == {"version", "given_at", "withdrawn_at"}
    assert latest["version"] == "demo-ai-2" and latest["withdrawn_at"] is None
    assert prior["version"] == "demo-ai-1" and prior["withdrawn_at"] is not None
    assert [row["version"] for row in get(path, therapist).json()] == ["demo-therapist-1"]
