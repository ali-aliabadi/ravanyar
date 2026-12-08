from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_academic_workshop_links_only_a_reviewed_reading_and_keeps_case_link(
    sign_in: Callable[..., str],
) -> None:
    owner = therapist(sign_in, 984)
    other_organizer = therapist(sign_in, 985)
    learner = sign_in(make_phone(986))
    start = timezone.now() + timedelta(days=3)
    path = "/api/therapist/workshops"
    draft = {
        "title": "مطالعهٔ پژوهش نمونه",
        "description": "گفت‌وگو درباره پژوهش",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 4,
    }
    study_id = post(path, owner, draft).json()["id"]
    other_id = post(path, owner, draft | {"title": "کارگاه نمونهٔ دیگر"}).json()["id"]
    app = Client()
    choice = f"{path}/{study_id}/reading"
    case = f"{path}/{study_id}/study-case"
    reading = {"reading": "many-labs-2"}
    assert (
        app.put(choice, reading, "application/json", **bearer(other_organizer)).status_code == 404
    )
    assert app.put(choice, reading, "application/json", **bearer(learner)).status_code == 403
    assert (
        app.put(choice, {"reading": "unknown"}, "application/json", **bearer(owner)).status_code
        == 422
    )
    assert app.put(choice, reading, "application/json", **bearer(owner)).status_code == 204
    assert (
        app.put(case, {"case": "new-job"}, "application/json", **bearer(owner)).status_code == 204
    )
    filter_path = "/api/workshops?reading_only=true"
    assert get(filter_path, learner).json()["count"] == 0
    assert post(f"{path}/{study_id}/publish", owner).status_code == 204
    assert post(f"{path}/{other_id}/publish", owner).status_code == 204
    assert (
        app.put(choice, {"reading": None}, "application/json", **bearer(owner)).status_code == 409
    )
    (item,) = get(filter_path, learner).json()["items"]
    assert item["id"] == study_id and item["research_reading"] == "many-labs-2"
    assert item["study_case"] == "new-job"
    assert get("/api/workshops", learner).json()["count"] == 2
    assert app.delete(f"{path}/{study_id}/publish", **bearer(owner)).status_code == 204
    assert get(filter_path, learner).json()["count"] == 0
