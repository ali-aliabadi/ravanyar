from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Review, TherapistProfile, Workshop
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
MINE = "/api/therapist/workshops"
BROWSE = "/api/workshops"
JSON = "application/json"


def test_workshops_are_public_only_while_published_and_approved(
    sign_in: Callable[..., str],
) -> None:
    organizer = therapist(sign_in, 600)
    other = therapist(sign_in, 601)
    client = sign_in(make_phone(602))
    unapproved = sign_in(make_phone(603), role="therapist")
    start = timezone.now() + timedelta(days=5)
    content = {
        "title": "کارگاه نمونه",
        "description": "معرفی یک کارگاه آموزشی نمونه",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=2)).isoformat(),
        "capacity": 15,
    }
    assert post(MINE, client, content).status_code == 403
    assert post(MINE, unapproved, content).status_code == 403
    assert post(MINE, organizer, content | {"end_at": start.isoformat()}).status_code == 422
    draft = post(MINE, organizer, content)
    assert draft.status_code == 201
    identity = draft.json()["id"]
    assert get(MINE, organizer).json()["count"] == 1
    assert get(MINE, other).json()["count"] == 0
    assert get(BROWSE, client).json()["items"] == []
    publish = f"{MINE}/{identity}/publish"
    assert post(publish, other).status_code == 404
    assert post(publish, organizer).status_code == 204
    (workshop,) = get(BROWSE, client).json()["items"]
    assert workshop["title"] == content["title"] and workshop["capacity"] == 15
    assert "organizer_id" not in workshop and "phone" not in workshop
    app = Client()
    assert app.put(f"{MINE}/{identity}", content, JSON, **bearer(organizer)).status_code == 409
    profile = TherapistProfile.objects.get(pk=Workshop.objects.get(pk=identity).organizer_id)
    TherapistProfile.objects.filter(pk=profile.pk).update(status=Review.REJECTED)
    assert get(BROWSE, client).json()["count"] == 0
    TherapistProfile.objects.filter(pk=profile.pk).update(status=Review.APPROVED)
    assert app.delete(publish, **bearer(organizer)).status_code == 204
    updated = content | {"title": "عنوان تازه"}
    assert app.put(f"{MINE}/{identity}", updated, JSON, **bearer(organizer)).status_code == 204
    assert post(publish, organizer).status_code == 204
    assert get(BROWSE, client).json()["items"][0]["title"] == updated["title"]
    assert app.delete("/api/me", **bearer(organizer)).status_code == 204
    assert not Workshop.objects.filter(pk=identity).exists()
