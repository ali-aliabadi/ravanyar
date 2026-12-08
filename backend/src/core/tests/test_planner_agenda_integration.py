from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Booking, BookingStatus, Purpose, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_agenda_uses_tehran_boundaries_and_existing_permissions(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, finished_id = session(sign_in, 560, timedelta(hours=-2))
    other = sign_in(make_phone(562))
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    start = today + timedelta(days=1)
    assignment = f"/api/therapist/exercises/{finished_id}"
    inside = post(assignment, therapist, {"text": "تمرین آزمایشی", "due_on": start.isoformat()})
    assert inside.status_code == 201
    assert post(assignment, therapist, {"text": "تمرین بدون مهلت"}).status_code == 201
    outside = post(assignment, therapist, {"text": "تمرین قبلی", "due_on": today.isoformat()})
    assert outside.status_code == 201
    booking = Booking.objects.get(pk=finished_id)
    week_start = timezone.localtime(timezone.now(), ZoneInfo("Asia/Tehran")).replace(
        year=start.year, month=start.month, day=start.day, hour=0, minute=0, second=0, microsecond=0
    )
    for offset, status in (
        (timedelta(minutes=-1), BookingStatus.BOOKED),
        (timedelta(), BookingStatus.BOOKED),
        (timedelta(hours=1), BookingStatus.CANCELLED),
        (timedelta(hours=2), BookingStatus.MOVED),
        (timedelta(days=7), BookingStatus.BOOKED),
    ):
        slot = Slot.objects.create(
            therapist_id=booking.slot.therapist_id, start_at=week_start + offset
        )
        Booking.objects.create(client_id=booking.client_id, slot=slot, status=status)

    app = Client()
    path = "/api/me/planner/agenda"
    query = {"week": start.isoformat()}
    result = app.get(path, query, **bearer(client))
    assert result.status_code == 200 and result["Cache-Control"] == "no-store"
    assert len(result.json()["appointments"]) == 1
    assert datetime.fromisoformat(result.json()["appointments"][0]["start_at"]) == week_start
    assert result.json()["exercises"] == [
        {
            "id": inside.json()["id"],
            "due_on": start.isoformat(),
            "complete": False,
            "label": "تمرین آزمایشی",
        }
    ]
    assert AccessLog.objects.filter(purpose=Purpose.EXERCISE, actor_id=booking.client_id).exists()
    assert app.get(path, query, **bearer(other)).json() == {"appointments": [], "exercises": []}
    assert app.get(path, query, **bearer(therapist)).status_code == 403
    assert app.get(path, {"week": "9999-12-31"}, **bearer(client)).status_code == 422
