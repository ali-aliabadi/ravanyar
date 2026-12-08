from collections.abc import Callable

import pytest
from django.test import Client

from core.models import MentorRequest
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
LEARNER = "/api/me/mentoring-requests"
MENTOR = "/api/therapist/mentoring-requests"


def test_academic_session_requests_stay_between_the_participants(
    sign_in: Callable[..., str],
) -> None:
    mentor = therapist(sign_in, 703)
    other = therapist(sign_in, 704)
    learner = sign_in(make_phone(705))
    stranger = sign_in(make_phone(706))
    app = Client()

    def listing(token: str, topics: list[str]) -> int:
        return app.put(
            "/api/therapist/mentoring", {"topics": topics}, "application/json", **bearer(token)
        ).status_code

    assert listing(mentor, ["case_study"]) == 204
    (record,) = get("/api/academic-mentors", learner).json()["items"]
    fields = {"mentor_id": record["id"], "topic": "case_study"}
    assert post(LEARNER, learner, fields | {"topic": "study_skills"}).status_code == 404
    assert post(LEARNER, mentor, fields).status_code == 403
    sent = post(LEARNER, learner, fields)
    assert sent.status_code == 201
    identity = sent.json()["id"]
    assert post(LEARNER, learner, fields).json()["id"] == identity
    assert MentorRequest.objects.count() == 1
    assert get(LEARNER, stranger).json()["items"] == []
    assert get(MENTOR, other).json()["items"] == []
    inbox = get(MENTOR, mentor)
    assert inbox["Cache-Control"] == "no-store"
    (request,) = inbox.json()["items"]
    assert set(request) == {"id", "topic", "status", "created_at"}
    assert request["status"] == "pending"
    reply = f"{MENTOR}/{identity}/reply"
    assert post(reply, other, {"accepted": True}).status_code == 404
    assert post(reply, learner, {"accepted": True}).status_code == 403
    assert listing(mentor, []) == 204
    assert post(reply, mentor, {"accepted": True}).status_code == 404
    assert post(reply, mentor, {"accepted": False}).status_code == 204
    assert get(LEARNER, learner).json()["items"][0]["status"] == "declined"
    assert listing(mentor, ["case_study"]) == 204
    second = post(LEARNER, learner, fields).json()["id"]
    assert post(f"{MENTOR}/{second}/reply", mentor, {"accepted": True}).status_code == 204
    assert app.delete(f"{LEARNER}/{second}", **bearer(stranger)).status_code == 404
    assert app.delete(f"{LEARNER}/{second}", **bearer(learner)).status_code == 204
    assert get(LEARNER, learner).json()["items"][0]["status"] == "withdrawn"
    assert app.delete("/api/me", **bearer(mentor)).status_code == 204
    assert not MentorRequest.objects.exists()
