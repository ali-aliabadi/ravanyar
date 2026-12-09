from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Decision, Purpose, Workshop, WorkshopRegistration
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_academic_recap_requires_organizer_and_recorded_attendance(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 1260)
    other_organizer = therapist(sign_in, 1261)
    attended, missed, outsider = (sign_in(make_phone(n)) for n in range(1262, 1265))
    private = f"/api/workshops/{identity}/discussion-recap"
    editor = f"/api/therapist/workshops/{identity}/discussion-recap"
    registration = f"/api/workshops/{identity}/registration"
    publish = f"/api/therapist/workshops/{identity}/publish"
    handout = f"/api/therapist/workshops/{identity}/handout"
    recap = {"text": "Synthetic recap: <b>Evidence and hypotheses</b>"}
    app = Client()

    def put(path: str, token: str, body: dict[str, str]) -> int:
        return app.put(path, body, "application/json", **bearer(token)).status_code

    Workshop.objects.filter(pk=identity).update(capacity=2, research_reading="many-labs-2")
    workshop = Workshop.objects.get(pk=identity)
    assert post(registration, attended, ACKNOWLEDGEMENT).status_code == 204
    WorkshopRegistration.objects.filter(workshop=workshop).update(attended_at=workshop.start_at)
    assert post(registration, missed, ACKNOWLEDGEMENT).status_code == 204
    assert get(private, attended).status_code == 404
    assert put(editor, organizer, recap) == 404
    monkeypatch.setattr(timezone, "now", lambda: workshop.end_at + timedelta(minutes=1))
    Workshop.objects.filter(pk=identity).update(research_reading="")
    assert put(editor, organizer, recap) == 404
    Workshop.objects.filter(pk=identity).update(research_reading="many-labs-2")
    assert put(editor, other_organizer, recap) == 404
    assert put(editor, attended, recap) == 403
    assert put(editor, organizer, {"text": "x" * 2001}) == 422
    assert put(editor, organizer, recap) == 204
    workshop.refresh_from_db()
    assert workshop.discussion_recap_ct
    assert recap["text"].encode() not in workshop.discussion_recap_ct
    assert get(editor, organizer).json() == recap
    assert get(private, missed).status_code == 404
    assert get(private, outsider).status_code == 404
    visible = get(private, attended)
    assert visible.status_code == 200 and visible["Cache-Control"] == "no-store"
    assert visible.json() == recap
    assert AccessLog.objects.filter(
        purpose=Purpose.WORKSHOP_HANDOUT, decision=Decision.ALLOWED, actor__role="client"
    ).exists()
    assert get(handout, organizer).json() == {"text": ""}
    assert put(editor, organizer, {"text": "  "}) == 204
    assert get(private, attended).json() == {"text": ""}
    assert put(editor, organizer, recap) == 204
    assert app.delete(publish, **bearer(organizer)).status_code == 204
    assert get(private, attended).status_code == 404
    workshop.refresh_from_db()
    assert workshop.discussion_recap_ct is None
