from collections.abc import Callable

import pytest
from django.test import Client

from core.models import MentorListing, Review, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
SETTINGS = "/api/therapist/mentoring"
DIRECTORY = "/api/academic-mentors"


def test_mentor_directory_requires_explicit_opt_in_and_approval(
    sign_in: Callable[..., str],
) -> None:
    approved = therapist(sign_in, 692)
    unapproved = sign_in(make_phone(693), role="therapist")
    client = sign_in(make_phone(694))
    app = Client()

    def set_topics(token: str, *topics: str) -> int:
        return app.put(
            SETTINGS, {"topics": topics}, "application/json", **bearer(token)
        ).status_code

    assert Client().get(DIRECTORY).status_code == 401
    assert get(DIRECTORY, client).json()["items"] == []
    assert set_topics(client, "case_study") == 403
    assert set_topics(unapproved, "case_study") == 404
    assert set_topics(approved, "unknown") == 422
    assert get(SETTINGS, approved)["Cache-Control"] == "no-store"
    assert set_topics(approved, "case_study", "case_study", "research_methods") == 204
    info = get(SETTINGS, approved).json()
    assert info == {"topics": ["case_study", "research_methods"]}
    (mentor,) = get(f"{DIRECTORY}?topic=case_study", client).json()["items"]
    assert set(mentor) == {"id", "display_name", "title", "mentor_topics"}
    assert mentor["mentor_topics"] == info["topics"]
    assert get(f"{DIRECTORY}?topic=study_skills", client).json()["items"] == []
    profile = TherapistProfile.objects.get(status=Review.APPROVED)
    TherapistProfile.objects.filter(pk=profile.pk).update(status=Review.REJECTED)
    assert get(DIRECTORY, client).json()["items"] == []
    TherapistProfile.objects.filter(pk=profile.pk).update(status=Review.APPROVED)
    assert set_topics(approved) == 204
    assert get(DIRECTORY, client).json()["items"] == []
    assert set_topics(approved, "study_skills") == 204
    assert app.delete("/api/me", **bearer(approved)).status_code == 204
    assert not MentorListing.objects.filter(profile=profile).exists()
