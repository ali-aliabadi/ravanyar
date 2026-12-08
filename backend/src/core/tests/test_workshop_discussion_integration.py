from collections.abc import Callable

import pytest
from django.test import Client

from core.models import AccessLog, Purpose, Workshop, WorkshopRegistration
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_academic_discussion_requires_consent_and_suppresses_small_groups(
    sign_in: Callable[..., str],
) -> None:
    organizer, identity = published(sign_in, 990)
    other_organizer = therapist(sign_in, 991)
    attendees = [sign_in(make_phone(number)) for number in range(992, 998)]
    outsider = sign_in(make_phone(998))
    Workshop.objects.filter(pk=identity).update(capacity=6, research_reading="many-labs-2")
    seat = f"/api/workshops/{identity}/registration"
    response = f"/api/workshops/{identity}/discussion"
    results = f"/api/therapist/workshops/{identity}/discussion"
    app = Client()
    assert get(response, outsider).status_code == 404
    assert get(results, outsider).status_code == 403
    assert get(results, other_organizer).status_code == 404
    for attendee in attendees:
        assert post(seat, attendee, ACKNOWLEDGEMENT).status_code == 204

    notice = get(response, attendees[0])
    version = notice.json()["version"]
    assert notice["Cache-Control"] == "no-store" and notice.json()["topic"] is None

    def share(attendee: str, topic: str, consent: str = version) -> int:
        return app.put(
            response, {"topic": topic, "version": consent}, "application/json", **bearer(attendee)
        ).status_code

    assert share(outsider, "evidence") == 404
    assert share(attendees[0], "evidence", "outdated") == 422
    assert share(attendees[0], "personal-story") == 422
    for attendee in attendees[:4]:
        assert share(attendee, "evidence") == 204
    assert get(results, organizer).json() == {"topics": []}
    assert share(attendees[4], "evidence") == 204
    aggregate = get(results, organizer)
    assert aggregate["Cache-Control"] == "no-store" and aggregate.json() == {"topics": ["evidence"]}
    assert share(attendees[4], "evidence") == 204
    assert get(response, attendees[4]).json()["topic"] == "evidence"
    stored = WorkshopRegistration.objects.filter(workshop_id=identity).exclude(
        discussion_topic_ct=None
    )
    assert stored.count() == 5
    for row in stored:
        assert row.discussion_topic_ct is not None
        assert b"evidence" not in bytes(row.discussion_topic_ct)
    assert AccessLog.objects.filter(purpose=Purpose.WORKSHOP_DISCUSSION).exists()
    assert share(attendees[4], "methods") == 204
    assert get(results, organizer).json() == {"topics": []}
    assert share(attendees[5], "evidence") == 204
    assert get(results, organizer).json()["topics"] == ["evidence"]
    assert app.delete(seat, **bearer(attendees[5])).status_code == 204
    assert get(results, organizer).json()["topics"] == []
    assert get(response, attendees[5]).json()["topic"] is None
    assert app.delete(response, **bearer(attendees[0])).status_code == 204
    assert get(response, attendees[0]).json()["topic"] is None
    assert (
        app.delete(f"/api/therapist/workshops/{identity}/publish", **bearer(organizer)).status_code
        == 204
    )
    assert get(results, organizer).status_code == 404
    assert not stored.all().exists()
