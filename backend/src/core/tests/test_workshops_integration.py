from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Review, TherapistProfile, Workshop
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.workshop_registration import PARTICIPATION_VERSION

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
MINE = "/api/therapist/workshops"
BROWSE = "/api/workshops"
JSON = "application/json"
ACKNOWLEDGEMENT = {"version": PARTICIPATION_VERSION}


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


def test_hybrid_workshops_use_shared_capacity_and_private_instructions(
    sign_in: Callable[..., str],
) -> None:
    organizer = therapist(sign_in, 671)
    client = sign_in(make_phone(672))
    other = sign_in(make_phone(673))
    start = timezone.now() + timedelta(days=3)
    fields = {
        "title": "کارگاه ترکیبی ساختگی",
        "description": "توضیح نمونه",
        "delivery": "hybrid",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 1,
    }
    created = post(MINE, organizer, fields)
    assert created.status_code == 201
    identity = created.json()["id"]
    private = {"text": "نشانی حضوری نمونه\nhttps://example.test/remote"}
    owner_url = f"{MINE}/{identity}"
    app = Client()
    assert (
        app.put(f"{owner_url}/instructions", private, JSON, **bearer(organizer)).status_code == 204
    )
    assert post(f"{owner_url}/publish", organizer).status_code == 204
    (listed,) = get(BROWSE, client).json()["items"]
    assert listed["delivery"] == "hybrid"
    assert "example.test" not in str(listed)
    access = f"{BROWSE}/{identity}/instructions"
    assert get(access, client).status_code == 404
    assert post(f"{BROWSE}/{identity}/registration", client, ACKNOWLEDGEMENT).status_code == 204
    assert post(f"{BROWSE}/{identity}/registration", other, ACKNOWLEDGEMENT).status_code == 409
    assert get(access, other).status_code == 404
    assert get(access, client).json() == private
    (seat,) = get("/api/me/workshop-registrations", client).json()["items"]
    assert seat["delivery"] == "hybrid"


def test_price_terms_are_public_only_after_publish_and_block_free_reservation(
    sign_in: Callable[..., str],
) -> None:
    organizer = therapist(sign_in, 901)
    other = therapist(sign_in, 902)
    client = sign_in(make_phone(903))
    start = timezone.now() + timedelta(days=3)
    fields = {
        "title": "کارگاه آموزشی ساختگی",
        "description": "معرفی نمونه",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 2,
    }
    for invalid in (0, 999, 10**12 + 1, "20000", True):
        assert post(MINE, organizer, fields | {"price_rial": invalid}).status_code == 422
    result = post(MINE, organizer, fields | {"price_rial": 120_000})
    assert result.status_code == 201
    identity = result.json()["id"]
    path = f"{MINE}/{identity}"
    app = Client()
    assert get(BROWSE, client).json()["items"] == []
    assert app.put(path, fields, JSON, **bearer(other)).status_code == 404
    assert app.put(path, fields, JSON, **bearer(organizer)).status_code == 204
    assert get(MINE, organizer).json()["items"][0]["price_rial"] == 120_000
    assert post(f"{path}/publish", organizer).status_code == 204
    assert get(BROWSE, client).json()["items"][0]["price_rial"] == 120_000
    free = fields | {"price_rial": None}
    assert app.put(path, free, JSON, **bearer(organizer)).status_code == 409
    seat = f"{BROWSE}/{identity}/registration"
    assert post(seat, client, ACKNOWLEDGEMENT).status_code == 409
    assert not Workshop.objects.get(pk=identity).registrations.exists()
    assert app.delete(f"{path}/publish", **bearer(organizer)).status_code == 204
    assert app.put(path, free, JSON, **bearer(organizer)).status_code == 204
    assert post(f"{path}/publish", organizer).status_code == 204
    assert get(BROWSE, client).json()["items"][0]["price_rial"] is None
    assert post(seat, client, ACKNOWLEDGEMENT).status_code == 204


def test_workshop_objectives_follow_draft_and_publication_rules(
    sign_in: Callable[..., str],
) -> None:
    organizer = therapist(sign_in, 918)
    other = therapist(sign_in, 919)
    client = sign_in(make_phone(920))
    start = timezone.now() + timedelta(days=2)
    fields = {
        "title": "کارگاه ساختگی",
        "description": "معرفی نمونه",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 3,
    }
    goal = "مرور یک موقعیت آموزشی"
    goals = [goal, "گفت‌وگو دربارهٔ تمرین"]
    for invalid in ([" "], [goal] * 7, ["آ" * 181]):
        assert post(MINE, organizer, fields | {"objectives": invalid}).status_code == 422
    draft = post(MINE, organizer, fields | {"objectives": [" " + goal, goals[1]]})
    assert draft.status_code == 201
    identity = draft.json()["id"]
    path = f"{MINE}/{identity}"
    app = Client()
    assert get(BROWSE, client).json()["items"] == []
    assert get(MINE, other).json()["items"] == []
    assert app.put(path, fields, JSON, **bearer(organizer)).status_code == 204
    assert get(MINE, organizer).json()["items"][0]["objectives"] == goals
    assert post(f"{path}/publish", organizer).status_code == 204
    assert get(BROWSE, client).json()["items"][0]["objectives"] == goals
    empty = fields | {"objectives": []}
    assert app.put(path, empty, JSON, **bearer(organizer)).status_code == 409
    assert app.delete(f"{path}/publish", **bearer(organizer)).status_code == 204
    assert app.put(path, empty, JSON, **bearer(organizer)).status_code == 204
    assert get(MINE, organizer).json()["items"][0]["objectives"] == []


def test_workshop_audiences_filter_only_published_lists(sign_in: Callable[..., str]) -> None:
    organizer = therapist(sign_in, 921)
    client = sign_in(make_phone(922))
    start = timezone.now() + timedelta(days=2)
    fields = {
        "title": "کارگاه ساختگی",
        "description": "معرفی نمونه",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 3,
    }
    assert post(MINE, organizer, fields | {"audience": "invalid"}).status_code == 422
    adult = post(MINE, organizer, fields).json()["id"]
    couples = post(MINE, organizer, fields | {"audience": "couples"}).json()["id"]
    hidden = post(MINE, organizer, fields | {"audience": "professionals"}).json()["id"]
    app = Client()
    assert app.put(f"{MINE}/{couples}", fields, JSON, **bearer(organizer)).status_code == 204
    for identity in (adult, couples):
        assert post(f"{MINE}/{identity}/publish", organizer).status_code == 204
    rows = {row["id"]: row["audience"] for row in get(BROWSE, client).json()["items"]}
    assert rows == {adult: "general", couples: "couples"}
    assert hidden not in rows
    filtered = get(f"{BROWSE}?audience=couples", client)
    assert filtered.json()["count"] == 1 and filtered.json()["items"][0]["id"] == couples
    assert get(f"{BROWSE}?audience=professionals", client).json()["count"] == 0
    assert get(f"{BROWSE}?audience=invalid", client).status_code == 422
    assert post(f"{BROWSE}/{couples}/registration", client, ACKNOWLEDGEMENT).status_code == 204
