from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Purpose, Workshop, WorkshopRegistration
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, LIST, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"


def test_workshop_roster_consent_is_private_versioned_and_cleared_on_cancel(
    sign_in: Callable[..., str],
) -> None:
    organizer, workshop = published(sign_in, 948)
    attendee = sign_in(make_phone(949))
    outsider = sign_in(make_phone(950))
    path = f"/api/me/workshop-registrations/{workshop}/roster-alias"
    registration = f"{LIST}/{workshop}/registration"
    alias = "نام نمایشی ساختگی"
    app = Client()
    assert get(path, attendee).status_code == 404
    assert post(registration, attendee, ACKNOWLEDGEMENT).status_code == 204
    initial = get(path, attendee)
    assert initial["Cache-Control"] == "no-store"
    assert initial.json()["display_name"] is None
    data = {"display_name": alias, "version": initial.json()["notice_version"]}
    assert app.put(path, data, JSON, **bearer(outsider)).status_code == 404
    assert app.put(path, data, JSON, **bearer(organizer)).status_code == 403
    assert app.put(path, data | {"version": "old"}, JSON, **bearer(attendee)).status_code == 422
    assert app.put(path, data, JSON, **bearer(attendee)).status_code == 204
    report = get(path, attendee).json()
    assert report["display_name"] == alias and report["shared_at"]
    assert get(path, outsider).status_code == 404
    assert alias not in get(LIST, outsider).content.decode()
    seat = WorkshopRegistration.objects.get(workshop_id=workshop)
    assert seat.roster_name_ct is not None and alias.encode() not in bytes(seat.roster_name_ct)
    assert app.delete(path, **bearer(attendee)).status_code == 204
    assert get(path, attendee).json()["display_name"] is None
    assert app.put(path, data, JSON, **bearer(attendee)).status_code == 204
    assert app.delete(registration, **bearer(attendee)).status_code == 204
    seat.refresh_from_db()
    assert seat.roster_name_ct is None and seat.roster_shared_at is None


def test_only_the_verified_organizer_reads_live_consented_names(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, workshop = published(sign_in, 951)
    attendee = sign_in(make_phone(952))
    other = sign_in(make_phone(953))
    wrong_organizer = therapist(sign_in, 954)
    Workshop.objects.filter(pk=workshop).update(capacity=2)
    registration = f"{LIST}/{workshop}/registration"
    assert post(registration, attendee, ACKNOWLEDGEMENT).status_code == 204
    assert post(registration, other, ACKNOWLEDGEMENT).status_code == 204
    share = f"/api/me/workshop-registrations/{workshop}/roster-alias"
    roster = f"/api/therapist/workshops/{workshop}/consented-roster"
    app = Client()
    data = {
        "display_name": "نام نمایشی نمونه",
        "version": get(share, attendee).json()["notice_version"],
    }
    assert get(roster, organizer).json()["items"] == []
    assert get(roster, wrong_organizer).status_code == 404
    assert get(roster, attendee).status_code == 403
    assert app.put(share, data, JSON, **bearer(attendee)).status_code == 204
    result = get(roster, organizer)
    assert result["Cache-Control"] == "no-store"
    assert result.json() == {"items": [{"display_name": data["display_name"]}], "count": 1}
    seat = WorkshopRegistration.objects.get(workshop_id=workshop, roster_shared_at__isnull=False)
    assert AccessLog.objects.filter(
        actor=seat.workshop.organizer, subject=seat.client, purpose=Purpose.WORKSHOP_ROSTER
    ).exists()
    assert app.delete(share, **bearer(attendee)).status_code == 204
    assert get(roster, organizer).json()["items"] == []
    assert app.put(share, data, JSON, **bearer(attendee)).status_code == 204
    until = seat.workshop.end_at
    monkeypatch.setattr(timezone, "now", lambda: until + timedelta(seconds=1))
    assert get(roster, organizer).status_code == 404
    assert get(share, attendee).json()["display_name"] == data["display_name"]
    assert app.delete(share, **bearer(attendee)).status_code == 204
