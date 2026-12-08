from collections.abc import Callable

import pytest
from django.test import Client

from core.models import WorkshopRegistration
from core.tests.conftest import bearer, make_phone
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
