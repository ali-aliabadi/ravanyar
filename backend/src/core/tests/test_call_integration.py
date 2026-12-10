"""SPEC-0005: who can join a session's call, and when."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from core import rooms
from core.errors import RoomUnavailableError
from core.models import Account, Review, Slot, TherapistProfile, VideoRoom
from core.tests.conftest import bearer, make_phone

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("livekit_rooms"),
]
JSON = "application/json"


def post(path: str, token: str, body: dict[str, Any] | None = None) -> Any:
    return Client().post(path, body or {}, JSON, **bearer(token))


def get(path: str, token: str) -> Any:
    return Client().get(path, **bearer(token))


def session(sign_in: Callable[..., str], n: int, starts_in: timedelta) -> tuple[str, str, str]:
    """A therapist, a client and their booking; the slot is then moved to `starts_in`."""
    therapist = sign_in(make_phone(n), role="therapist")
    account = Account.objects.get(role="therapist", therapist_profile__isnull=True)
    TherapistProfile.objects.create(account=account, display_name="دکتر", status=Review.APPROVED)
    when = (timezone.now() + timedelta(days=3)).isoformat()
    slot_id = post("/api/therapist/slots", therapist, {"start_at": when}).json()["id"]
    client = sign_in(make_phone(n + 1))
    booking_id: str = post("/api/bookings", client, {"slot_id": slot_id}).json()["id"]
    Slot.objects.filter(pk=slot_id).update(start_at=timezone.now() + starts_in)
    return therapist, client, booking_id


def test_parties_join_inside_the_window(
    sign_in: Callable[..., str], livekit_rooms: list[UUID]
) -> None:
    therapist, client, booking_id = session(sign_in, 800, timedelta(minutes=5))
    mine = get(f"/api/bookings/{booking_id}/call", client)
    assert mine.status_code == 200
    assert mine["Cache-Control"] == "no-store"
    assert (mine.json()["role"], mine.json()["assistant"]) == ("client", False)
    theirs = get(f"/api/bookings/{booking_id}/call", therapist).json()
    assert theirs["role"] == "therapist"
    assert theirs["closes_at"] == mine.json()["closes_at"]
    assert livekit_rooms == [UUID(booking_id)] * 2
    slots = get("/api/therapist/slots", therapist).json()
    assert slots[0]["booking_id"] == booking_id  # the therapist's join button has an id


def test_call_waits_for_room_control(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, booking_id = session(sign_in, 1151, timedelta(minutes=5))

    def fail(room: UUID) -> None:
        raise RoomUnavailableError

    monkeypatch.setattr("core.rooms.ensure_room", fail)
    response = get(f"/api/bookings/{booking_id}/call", client)
    assert response.status_code == 503
    assert response.json() == {"detail": "room_unavailable"}


@pytest.mark.parametrize("starts_in", [timedelta(minutes=11), timedelta(minutes=-61)])
def test_no_call_outside_window(sign_in: Callable[..., str], starts_in: timedelta) -> None:
    _, client, booking_id = session(sign_in, 802, starts_in)
    assert get(f"/api/bookings/{booking_id}/call", client).status_code == 409


def test_call_window_is_private_and_does_not_prepare_a_room(
    sign_in: Callable[..., str], livekit_rooms: list[UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    now = timezone.now().replace(microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: now)
    therapist, client, booking_id = session(sign_in, 1718, timedelta(minutes=11))
    outsider = sign_in(make_phone(1720))
    path = f"/api/bookings/{booking_id}/call-window"
    opened = get(path, client)
    assert opened.status_code == 200 and opened["Cache-Control"] == "no-store"
    window = {field: datetime.fromisoformat(value) for field, value in opened.json().items()}
    assert window == {
        "opens_at": now + timedelta(minutes=1),
        "closes_at": now + timedelta(minutes=71),
        "server_now": now,
    }
    assert get(path, therapist).json() == opened.json()
    assert get(path, outsider).status_code == 404
    assert not livekit_rooms and not VideoRoom.objects.exists()
    join = f"/api/bookings/{booking_id}/call"
    assert get(join, client).status_code == 409
    now += timedelta(minutes=1)
    assert get(join, client).status_code == 200
    assert livekit_rooms == [UUID(booking_id)]
    assert post(f"/api/bookings/{booking_id}/cancel", client).status_code == 200
    assert get(path, therapist).status_code == 409


def test_no_call_for_others_or_cancelled(sign_in: Callable[..., str]) -> None:
    _, client, booking_id = session(sign_in, 804, timedelta(minutes=5))
    stranger = sign_in(make_phone(806))
    assert get(f"/api/bookings/{booking_id}/call", stranger).status_code == 404
    other_therapist = sign_in(make_phone(807), role="therapist")
    assert get(f"/api/bookings/{booking_id}/call", other_therapist).status_code == 404
    post(f"/api/bookings/{booking_id}/cancel", client)
    assert get(f"/api/bookings/{booking_id}/call", client).status_code == 409


def test_cancel_and_move_end_the_room(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    ended: list[UUID] = []
    monkeypatch.setattr("core.rooms.end_room", ended.append)
    therapist, client, booking_id = session(sign_in, 808, timedelta(days=2))
    later = (timezone.now() + timedelta(days=4)).isoformat()
    slot_id = post("/api/therapist/slots", therapist, {"start_at": later}).json()["id"]
    with django_capture_on_commit_callbacks(execute=True):
        moved = post(f"/api/bookings/{booking_id}/move", client, {"slot_id": slot_id}).json()
    with django_capture_on_commit_callbacks(execute=True):
        post(f"/api/bookings/{moved['id']}/cancel", client)
    assert [str(b) for b in ended] == [booking_id, moved["id"]]


def test_due_room_closure_retries_and_prevents_reprovisioning(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client, booking_id = session(sign_in, 1153, timedelta(minutes=5))
    path = f"/api/bookings/{booking_id}/call"
    assert get(path, client).status_code == 200
    ended = iter((False, True))
    attempts: list[UUID] = []

    def end(room: UUID) -> bool:
        attempts.append(room)
        return next(ended)

    monkeypatch.setattr(rooms, "end_room", end)
    rooms.close_overdue()
    assert attempts == []
    VideoRoom.objects.filter(pk=booking_id).update(closes_at=timezone.now())
    rooms.close_overdue()
    assert VideoRoom.objects.get(pk=booking_id).closed_at is None
    rooms.close_overdue()
    assert VideoRoom.objects.get(pk=booking_id).closed_at is not None
    rooms.close_overdue()
    assert attempts == [UUID(booking_id)] * 2
    assert get(path, client).status_code == 409


def test_erasing_a_participant_closes_their_open_room(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    therapist, client, identity = session(sign_in, 1155, timedelta(minutes=-1))
    path = f"/api/bookings/{identity}/call"
    assert get(path, therapist).status_code == 200
    ended: list[UUID] = []

    def end(room: UUID) -> bool:
        ended.append(room)
        return True

    monkeypatch.setattr(rooms, "end_room", end)
    with django_capture_on_commit_callbacks(execute=True):
        assert Client().delete("/api/me", **bearer(client)).status_code == 204
    assert ended == [UUID(identity)]
    assert get(path, therapist).status_code == 409
    assert VideoRoom.objects.get(pk=identity).closed_at is not None
