from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Booking, BookingStatus, NoteStatus, SessionAiConsent, SessionNote
from core.tests.conftest import bearer, make_phone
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


@pytest.mark.parametrize("status", [NoteStatus.DRAFTED, NoteStatus.CONFIRMED])
def test_receipt_withdrawal_after_call_closure_applies_note_rules(
    sign_in: Callable[..., str], status: NoteStatus
) -> None:
    therapist, client, identity = session(sign_in, 1274, timedelta(days=-1))
    booking = Booking.objects.get(pk=identity)
    SessionAiConsent.objects.create(booking=booking, account=booking.client, version="demo-ai")
    SessionAiConsent.objects.create(
        booking=booking, account=booking.slot.therapist, version="demo-ai"
    )
    SessionNote.objects.create(booking=booking, status=status)
    path = f"/api/bookings/{identity}/ai-consent"
    assert get(path, client).json()["active"] is False
    assert get(f"{path}/history", client).json()[0]["withdrawn_at"] is None
    response = Client().put(path, {"enabled": False}, "application/json", **bearer(client))
    assert response.status_code == 200
    assert get(f"{path}/history", client).json()[0]["withdrawn_at"] is not None
    assert get(f"{path}/history", therapist).json()[0]["withdrawn_at"] is None
    assert SessionNote.objects.filter(booking=booking).exists() == (status == NoteStatus.CONFIRMED)
