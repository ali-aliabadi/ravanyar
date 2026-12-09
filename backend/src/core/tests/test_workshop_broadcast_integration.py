import base64
import json
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from core import rooms
from core.models import VideoRoom, Workshop
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, published
from core.workshop_broadcast import VERSION

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


@pytest.fixture
def control(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, str | int]]]:
    operations: list[tuple[str, dict[str, str | int]]] = []

    def record(operation: str, payload: dict[str, str | int]) -> int:
        operations.append((operation, payload))
        return 200

    monkeypatch.setattr(rooms, "_control", record)
    return operations


def claims(response: Any) -> dict[str, Any]:
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    piece = response.json()["token"].split(".")[1]
    decoded: dict[str, Any] = json.loads(base64.urlsafe_b64decode(piece + "=="))
    return decoded


def begin(identity: str, delivery: str = "online") -> None:
    now = timezone.now()
    Workshop.objects.filter(pk=identity).update(
        delivery=delivery, start_at=now - timedelta(minutes=1), end_at=now + timedelta(hours=1)
    )


def test_owner_and_registered_viewer_have_separate_private_grants(
    sign_in: Callable[..., str], control: list[tuple[str, dict[str, str | int]]]
) -> None:
    organizer, identity = published(sign_in, 700)
    other = therapist(sign_in, 701)
    viewer, outsider = (sign_in(make_phone(number)) for number in (702, 703))
    mine = f"/api/therapist/workshops/{identity}/broadcast"
    watch = f"/api/workshops/{identity}/watch"
    seat = f"/api/workshops/{identity}/registration"
    app = Client()
    assert post(seat, viewer, ACKNOWLEDGEMENT).status_code == 204
    assert post(seat, outsider, ACKNOWLEDGEMENT).status_code == 409
    assert app.post(watch).status_code == 401
    assert post(mine, organizer, {"version": VERSION}).status_code == 409
    assert post(watch, viewer).status_code == 409
    assert app.delete(seat, **bearer(viewer)).status_code == 204
    assert post(seat, outsider, ACKNOWLEDGEMENT).status_code == 204
    begin(identity, "in_person")
    assert post(mine, organizer, {"version": VERSION}).status_code == 409
    begin(identity, "hybrid")
    notice = get("/api/therapist/workshops/broadcast/notice", organizer)
    assert notice.status_code == 200 and notice.json()["version"] == VERSION
    assert post(mine, organizer, {"version": "stale"}).status_code == 422
    assert post(mine, other, {"version": VERSION}).status_code == 404
    assert post(mine, outsider, {"version": VERSION}).status_code == 403
    assert post(watch, outsider).status_code == 409
    assert control == []

    publisher = claims(post(mine, organizer, {"version": VERSION}))
    receiver = claims(post(watch, outsider))
    row = Workshop.objects.get(pk=identity)
    room = str(row.broadcast_id)
    assert room != identity
    assert publisher["sub"] == "organizer"
    assert publisher["video"] == {
        "room": room,
        "roomJoin": True,
        "canPublish": True,
        "canPublishData": False,
        "canSubscribe": False,
        "canPublishSources": ["camera", "microphone"],
    }
    assert receiver["video"] == {
        "room": room,
        "roomJoin": True,
        "canPublish": False,
        "canPublishData": False,
        "canSubscribe": True,
        "hidden": True,
    }
    assert len(receiver["sub"]) == 64
    assert 0 < receiver["exp"] - int(timezone.now().timestamp()) <= 60
    assert row.broadcast_started_at and row.broadcast_version == VERSION
    assert VideoRoom.objects.get(pk=room).closes_at == row.end_at
    assert control == [("CreateRoom", {"name": room, "max_participants": 2})]
    assert post(watch, viewer).status_code == 404
    assert app.delete(mine, **bearer(other)).status_code == 404


@pytest.mark.parametrize(
    "reason", ["finish", "withdraw", "review", "organizer-erasure", "deadline"]
)
def test_broadcast_closes_and_cannot_issue_another_grant(
    sign_in: Callable[..., str],
    control: list[tuple[str, dict[str, str | int]]],
    django_capture_on_commit_callbacks: Any,
    reason: str,
) -> None:
    organizer, identity = published(sign_in, 704)
    viewer = sign_in(make_phone(705))
    owner_path = f"/api/therapist/workshops/{identity}"
    mine = f"{owner_path}/broadcast"
    watch = f"/api/workshops/{identity}/watch"
    assert (
        post(f"/api/workshops/{identity}/registration", viewer, ACKNOWLEDGEMENT).status_code == 204
    )
    begin(identity)
    room = claims(post(mine, organizer, {"version": VERSION}))["video"]["room"]
    app = Client()
    with django_capture_on_commit_callbacks(execute=True):
        if reason == "review":
            profile = {
                "display_name": "ارائه‌دهنده نمونه",
                "title": "",
                "bio": "",
                "specialties": [],
            }
            updated = app.put(
                "/api/therapist/profile", profile, "application/json", **bearer(organizer)
            )
            assert updated.status_code == 200 and updated.json()["status"] == "submitted"
        elif reason == "deadline":
            expired = timezone.now() - timedelta(seconds=1)
            Workshop.objects.filter(pk=identity).update(end_at=expired)
            VideoRoom.objects.filter(pk=room).update(closes_at=expired)
            rooms.close_overdue()
        else:
            path = {
                "finish": mine,
                "withdraw": f"{owner_path}/publish",
                "organizer-erasure": "/api/me",
            }[reason]
            assert app.delete(path, **bearer(organizer)).status_code == 204
    assert control[-1] == ("DeleteRoom", {"room": room})
    assert VideoRoom.objects.get(pk=room).closed_at is not None
    assert post(watch, viewer).status_code in (404, 409)
    assert post(mine, organizer, {"version": VERSION}).status_code in (401, 403, 409)


def test_erasing_viewer_closes_old_room_and_allows_fresh_broadcast(
    sign_in: Callable[..., str],
    control: list[tuple[str, dict[str, str | int]]],
    django_capture_on_commit_callbacks: Any,
) -> None:
    organizer, identity = published(sign_in, 706)
    viewer = sign_in(make_phone(707))
    mine = f"/api/therapist/workshops/{identity}/broadcast"
    watch = f"/api/workshops/{identity}/watch"
    assert (
        post(f"/api/workshops/{identity}/registration", viewer, ACKNOWLEDGEMENT).status_code == 204
    )
    begin(identity)
    room = claims(post(mine, organizer, {"version": VERSION}))["video"]["room"]
    assert claims(post(watch, viewer))["video"]["room"] == room
    with django_capture_on_commit_callbacks(execute=True):
        assert Client().delete("/api/me", **bearer(viewer)).status_code == 204
    assert control[-1] == ("DeleteRoom", {"room": room})
    assert Workshop.objects.get(pk=identity).broadcast_id is None
    assert post(watch, viewer).status_code == 401
    replacement = claims(post(mine, organizer, {"version": VERSION}))["video"]["room"]
    assert UUID(replacement) != UUID(room)
