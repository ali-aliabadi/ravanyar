from collections.abc import Callable
from datetime import timedelta
from uuid import uuid4

import pytest
from django.test import Client
from django.utils import timezone

from core import workshop_turn_queue
from core.models import Workshop
from core.models.workshop import WorkshopTurn
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"


def test_in_person_academic_turns_are_private_ordered_and_ephemeral(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 1650)
    bystander = therapist(sign_in, 1651)
    first, second, outsider = (sign_in(make_phone(n)) for n in (1652, 1653, 1654))
    session = Workshop.objects.get(pk=identity)
    fake_now = timezone.now()
    monkeypatch.setattr(timezone, "now", lambda: fake_now)
    registration = f"/api/workshops/{identity}/registration"
    turn = f"/api/workshops/{identity}/discussion-turn"
    queue = f"/api/therapist/workshops/{identity}/discussion-turns"
    Workshop.objects.filter(pk=identity).update(
        delivery="in_person", research_reading="preregistration", capacity=3
    )
    assert post(registration, first, ACKNOWLEDGEMENT).status_code == 204
    assert post(registration, second, ACKNOWLEDGEMENT).status_code == 204
    assert get(turn, first).status_code == 404
    fake_now = session.start_at + timedelta(minutes=1)
    assert get(turn, outsider).status_code == 404
    assert get(queue, first).status_code == 403
    assert get(queue, bystander).status_code == 404
    response = get(turn, first)
    assert response["Cache-Control"] == "no-store"
    notice = response.json()["version"]
    app = Client()

    def request(actor: str, version: str = notice) -> int:
        return app.put(turn, {"version": version}, JSON, **bearer(actor)).status_code

    assert request(first, "obsolete") == 422
    assert request(first) == 204
    assert request(first) == 204
    assert WorkshopTurn.objects.count() == 1
    first_ticket = get(queue, organizer).json()["waiting"]
    fake_now += timedelta(seconds=1)
    assert request(second) == 204
    overview = get(queue, organizer)
    assert overview["Cache-Control"] == "no-store"
    assert overview.json() == {"waiting": first_ticket, "called": None}
    assert app.put(f"{queue}/{uuid4()}", **bearer(organizer)).status_code == 409
    assert app.put(f"{queue}/{first_ticket}", **bearer(organizer)).status_code == 204
    assert get(turn, first).json() == {"state": "called", "version": notice}
    assert get(turn, second).json() == {"state": "waiting", "version": notice}
    second_ticket = get(queue, organizer).json()["waiting"]
    assert app.put(f"{queue}/{second_ticket}", **bearer(organizer)).status_code == 409
    assert app.delete(f"{queue}/{first_ticket}", **bearer(organizer)).status_code == 204
    assert get(turn, first).json()["state"] == "none"
    assert app.delete(turn, **bearer(second)).status_code == 204
    assert get(queue, organizer).json() == {"waiting": None, "called": None}
    assert request(first) == 204
    fake_now = session.end_at
    assert get(turn, first).status_code == 404
    assert get(queue, organizer).status_code == 404
    assert workshop_turn_queue.expire() == 1
    assert not WorkshopTurn.objects.exists()
