from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import Account, AppointmentTechnicalReport, Booking, Role, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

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


def test_missed_appointment_can_be_reported_after_the_scheduled_end(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, identity = session(sign_in, 1784, timedelta(minutes=-20))
    path = f"/api/bookings/{identity}/technical-report"
    app = Client()
    choice = {"category": "missed_session"}
    assert get(path, client).json()["can_report_missed"] is False
    assert app.put(path, choice, JSON, **bearer(client)).status_code == 409
    end = Booking.objects.get(pk=identity).slot.start_at + timedelta(minutes=50)
    monkeypatch.setattr(timezone, "now", lambda: end)
    assert get(path, client).json()["can_report_missed"] is True
    for participant in (client, therapist):
        assert app.put(path, choice, JSON, **bearer(participant)).status_code == 204
        assert get(path, participant).json()["category"] == "missed_session"


@pytest.mark.parametrize("change", ["cancel", "move"])
def test_client_can_report_scheduling_after_a_booking_changes(
    sign_in: Callable[..., str], change: str
) -> None:
    therapist, client, identity = session(sign_in, 1805, timedelta(hours=2))
    outsider = sign_in(make_phone(1807))
    changes = {}
    if change == "move":
        start = (timezone.now() + timedelta(days=2)).isoformat()
        slot = post("/api/therapist/slots", therapist, {"start_at": start}).json()["id"]
        changes = {"slot_id": slot}
    assert post(f"/api/bookings/{identity}/{change}", client, changes).status_code == 200
    path = f"/api/bookings/{identity}/technical-report"
    app = Client()
    assert get(path, client).json()["scheduling_only"] is True
    assert get(path, outsider).status_code == 404
    assert app.put(path, {"category": "video"}, JSON, **bearer(client)).status_code == 409
    assert app.put(path, {"category": "scheduling"}, JSON, **bearer(therapist)).status_code == 409
    assert app.put(path, {"category": "scheduling"}, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json()["shared_at"] is None
    Booking.objects.filter(pk=identity).update(cancelled_at=timezone.now() - timedelta(days=30))
    expired = get(path, client).json()
    assert expired["category"] == "scheduling" and expired["can_submit"] is False
    assert app.put(path, {"category": "scheduling"}, JSON, **bearer(client)).status_code == 409
    assert app.delete(path, **bearer(client)).status_code == 204


@pytest.mark.parametrize(
    "updated_category", ["video", "scheduling", "late_start", "missed_session"]
)
def test_technical_review_requires_current_owner_sharing_and_stops_on_change(
    sign_in: Callable[..., str],
    updated_category: str,
) -> None:
    therapist, client, identity = session(sign_in, 928, timedelta(hours=-2))
    admin_phone = make_phone(930)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role=Role.ADMIN)
    path = f"/api/bookings/{identity}/technical-report"
    share = f"{path}/review"
    queue = "/api/admin/appointment-support-reviews"
    app = Client()
    report = {"category": "audio"}
    assert app.put(path, report, JSON, **bearer(client)).status_code == 204
    assert get(queue, admin).json()["items"] == []
    notice = get(path, client).json()["review_version"]
    consent = {"version": notice, "category": "audio"}
    assert app.put(share, consent | {"version": "old"}, JSON, **bearer(client)).status_code == 422
    assert app.put(share, consent, JSON, **bearer(therapist)).status_code == 404
    assert app.put(share, consent, JSON, **bearer(client)).status_code == 204
    assert get(queue, client).status_code == 403
    result = get(queue, admin)
    assert result["Cache-Control"] == "no-store"
    (queued,) = result.json()["items"]
    assert set(queued) == {"id", "category", "shared_at"} and queued["category"] == "audio"
    assert get(path, admin).status_code == 404
    assert app.put(path, report, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json()["shared_at"] == queued["shared_at"]
    review = f"{queue}/{queued['id']}"
    assert post(review, therapist).status_code == 403
    assert post(review, admin).status_code == 204
    seen = get(path, client).json()["reviewed_at"]
    assert seen
    assert post(review, admin).status_code == 204
    assert get(path, client).json()["reviewed_at"] == seen
    assert get(queue, admin).json()["items"] == []
    assert app.put(path, {"category": updated_category}, JSON, **bearer(client)).status_code == 204
    updated = get(path, client).json()
    assert updated["category"] == updated_category and updated["shared_at"] is None
    assert post(review, admin).status_code == 404
    assert app.put(share, consent, JSON, **bearer(client)).status_code == 409
    assert (
        app.put(share, consent | {"category": updated_category}, JSON, **bearer(client)).status_code
        == 204
    )
    assert get(queue, admin).json()["items"][0]["category"] == updated_category
    assert post(review, admin).status_code == 404
    assert app.delete(share, **bearer(client)).status_code == 204
    assert get(path, client).json()["category"] == updated_category
    assert get(queue, admin).json()["items"] == []
