from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Workshop
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.workshop_registration import PARTICIPATION_VERSION

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_workshop_agenda_is_timed_and_visible_only_to_active_registrants(
    sign_in: Callable[..., str],
) -> None:
    owner = therapist(sign_in, 977)
    other_organizer = therapist(sign_in, 978)
    learner, other = (sign_in(make_phone(number)) for number in (979, 980))
    start = timezone.now() + timedelta(days=4)
    draft = {
        "title": "کارگاه نمونه",
        "description": "گفت‌وگو و تمرین ساختگی",
        "delivery": "in_person",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(minutes=45)).isoformat(),
        "capacity": 4,
    }
    identity = post("/api/therapist/workshops", owner, draft).json()["id"]
    item = f"/api/therapist/workshops/{identity}"
    agenda = f"{item}/agenda"
    public = f"/api/workshops/{identity}/agenda"
    delayed = {"kind": "practice", "minutes_after_start": 30}
    first = {"kind": "welcome", "minutes_after_start": 0}
    app = Client()

    def update(stages: list[dict[str, object]], actor: str = owner) -> int:
        return app.put(agenda, {"stages": stages}, "application/json", **bearer(actor)).status_code

    assert get(agenda, owner).json() == []
    assert get(agenda, other_organizer).status_code == 404
    assert update([first], other_organizer) == 404
    assert update([first], learner) == 403
    assert update([{"kind": "invented", "minutes_after_start": 20}]) == 422
    assert update([first] * 9) == 422
    assert update([first, first]) == 409
    assert update([delayed | {"minutes_after_start": 45}]) == 409
    assert update([delayed, first]) == 204
    short = draft | {"end_at": (start + timedelta(minutes=30)).isoformat()}
    assert app.put(item, short, "application/json", **bearer(owner)).status_code == 409
    assert get(public, learner).status_code == 404
    assert post(f"{item}/publish", owner).status_code == 204
    registration = f"/api/workshops/{identity}/registration"
    assert post(registration, learner, {"version": PARTICIPATION_VERSION}).status_code == 204
    visible = get(public, learner)
    assert visible["Cache-Control"] == "no-store"
    early, late = visible.json()
    assert early["kind"] == first["kind"] and late["kind"] == delayed["kind"]
    assert set(early) == {"kind", "minutes_after_start", "start_at"}
    assert early["start_at"] < late["start_at"] and late["minutes_after_start"] == 30
    assert get(public, other).status_code == 404
    assert app.delete(registration, **bearer(learner)).status_code == 204
    assert get(public, learner).status_code == 404


def test_attendee_exports_only_future_workshop_stages_with_private_alarm(
    sign_in: Callable[..., str],
) -> None:
    owner = therapist(sign_in, 999)
    learner, other = (sign_in(make_phone(number)) for number in (1000, 1001))
    start = timezone.now() + timedelta(days=3)
    path = "/api/therapist/workshops"
    title = "کارگاه آموزشی ساختگی"
    draft = {
        "title": title,
        "description": "تمرین نمونه",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 3,
    }
    identity = post(path, owner, draft).json()["id"]
    item = f"{path}/{identity}"
    agenda = f"{item}/agenda"
    client_path = f"/api/workshops/{identity}/agenda/calendar"
    stages = [
        {"kind": "welcome", "minutes_after_start": 0},
        {"kind": "practice", "minutes_after_start": 20},
        {"kind": "wrap", "minutes_after_start": 45},
    ]
    app = Client()
    assert (
        app.put(agenda, {"stages": stages}, "application/json", **bearer(owner)).status_code == 204
    )
    assert post(f"{item}/publish", owner).status_code == 204
    assert get(client_path, learner).status_code == 404
    register = f"/api/workshops/{identity}/registration"
    assert post(register, learner, {"version": PARTICIPATION_VERSION}).status_code == 204
    assert get(f"{client_path}?minutes_before=121", learner).status_code == 422
    assert get(client_path, other).status_code == 404

    current = timezone.now() - timedelta(minutes=15)
    Workshop.objects.filter(pk=identity).update(
        start_at=current, end_at=current + timedelta(hours=1)
    )
    first = get(f"{client_path}?minutes_before=0", learner)
    assert first["Content-Type"] == "text/calendar; charset=utf-8"
    assert first["Cache-Control"] == "no-store"
    assert "workshop-stages.ics" in first["Content-Disposition"]
    text = first.content.decode()
    assert text.count("BEGIN:VEVENT") == 2
    assert text.count("SUMMARY:Workshop schedule") == 2
    assert text.count("TRIGGER:PT0S") == 2
    assert title not in text and identity not in text and "practice" not in text

    def event_ids(calendar: str) -> set[str]:
        return {line for line in calendar.splitlines() if line.startswith("UID:")}

    second = get(client_path, learner).content.decode()
    assert len(event_ids(text)) == 2 and event_ids(text) == event_ids(second)
    assert second.count("TRIGGER:-PT30M") == 2
    assert app.delete(f"{item}/publish", **bearer(owner)).status_code == 204
    assert get(client_path, learner).status_code == 404
