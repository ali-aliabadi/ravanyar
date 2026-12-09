from collections.abc import Callable
from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from core.models import Booking, Review, Slot, TherapistProfile
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/appointment-reminder"


def test_in_app_reminder_returns_the_owners_active_booking_window(
    sign_in: Callable[..., str],
) -> None:
    therapist, owner, booking = session(sign_in, 7910, timedelta(hours=25))
    outsider = sign_in(make_phone(7912))
    other_therapist = sign_in(make_phone(7913), role="therapist")
    assert get(PATH, outsider).json() is None
    assert get(PATH, other_therapist).json() is None
    reply = get(PATH, owner)
    assert reply.status_code == 200 and reply["Cache-Control"] == "no-store"
    data = reply.json()
    assert data["booking_id"] == booking
    start = datetime.fromisoformat(data["starts_at"])
    assert datetime.fromisoformat(data["reminds_at"]) == start - timedelta(hours=24)
    assert datetime.fromisoformat(data["joins_at"]) == start - timedelta(minutes=10)
    assert datetime.fromisoformat(data["closes_at"]) == start + timedelta(minutes=60)
    assert get(PATH, therapist).json() == data
    row = Booking.objects.get(pk=booking)
    profile = TherapistProfile.objects.filter(account__slots__id=row.slot_id)
    profile.update(status=Review.REJECTED)
    assert get(PATH, therapist).json() is None
    assert get(PATH, owner).json() == data
    profile.update(status=Review.APPROVED)
    Slot.objects.filter(pk=row.slot_id).update(start_at=timezone.now() - timedelta(minutes=30))
    assert get(PATH, owner).json()["booking_id"] == booking
    Slot.objects.filter(pk=row.slot_id).update(start_at=timezone.now() - timedelta(minutes=61))
    assert get(PATH, owner).json() is None
    Slot.objects.filter(pk=row.slot_id).update(start_at=timezone.now() + timedelta(days=1))
    assert post(f"/api/therapist/slots/{row.slot_id}/cancel", therapist).status_code == 200
    assert get(PATH, owner).json() is None
    assert get(PATH, therapist).json() is None
