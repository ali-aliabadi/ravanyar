from collections.abc import Callable
from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from core.models import Booking, Slot
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/appointment-reminder"


def test_in_app_reminder_returns_the_owners_active_booking_window(
    sign_in: Callable[..., str],
) -> None:
    therapist, owner, booking = session(sign_in, 7910, timedelta(hours=25))
    outsider = sign_in(make_phone(7912))
    assert get(PATH, therapist).status_code == 403
    assert get(PATH, outsider).json() is None
    reply = get(PATH, owner)
    assert reply.status_code == 200 and reply["Cache-Control"] == "no-store"
    data = reply.json()
    assert data["booking_id"] == booking
    start = datetime.fromisoformat(data["starts_at"])
    assert datetime.fromisoformat(data["reminds_at"]) == start - timedelta(hours=24)
    assert datetime.fromisoformat(data["joins_at"]) == start - timedelta(minutes=10)
    assert datetime.fromisoformat(data["closes_at"]) == start + timedelta(minutes=60)
    row = Booking.objects.get(pk=booking)
    Slot.objects.filter(pk=row.slot_id).update(start_at=timezone.now() - timedelta(minutes=30))
    assert get(PATH, owner).json()["booking_id"] == booking
    Slot.objects.filter(pk=row.slot_id).update(start_at=timezone.now() - timedelta(minutes=61))
    assert get(PATH, owner).json() is None
    Slot.objects.filter(pk=row.slot_id).update(start_at=timezone.now() + timedelta(days=1))
    assert post(f"/api/therapist/slots/{row.slot_id}/cancel", therapist).status_code == 200
    assert get(PATH, owner).json() is None
