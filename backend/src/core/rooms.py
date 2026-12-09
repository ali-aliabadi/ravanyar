"""SPEC-0005: LiveKit access tokens and room control. Standard library only (ADR 0007).

A token is an HS256 JWT under the LiveKit secret. It names a role (`client`, `therapist`,
`assistant`) and a room (the booking id): never an account id, a name or a phone.
"""

import base64
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timedelta
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models.functions import Least
from django.utils import timezone

from core.errors import RoomUnavailableError, WrongStateError
from core.models import VideoRoom

log = logging.getLogger(__name__)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sign(claims: dict[str, Any]) -> str:
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    mac = hmac.new(
        settings.LIVEKIT_API_SECRET.encode(), f"{header}.{body}".encode(), hashlib.sha256
    )
    return f"{header}.{body}.{_b64(mac.digest())}"


def token(
    identity: str,
    room: UUID,
    expires: datetime,
    *,
    workshop_role: Literal["organizer", "viewer"] | None = None,
) -> str:
    """Join `room` as `identity` until `expires` with scoped media permissions."""
    listener = identity == "assistant" or workshop_role == "viewer"
    grant: dict[str, object] = {
        "room": str(room),
        "roomJoin": True,
        "canPublish": not listener,
        "canPublishData": False,
        "canSubscribe": workshop_role != "organizer",
    }
    if workshop_role == "viewer":
        grant["hidden"] = True
    elif workshop_role == "organizer":
        grant["canPublishSources"] = ["camera", "microphone"]
    claims = {
        "iss": settings.LIVEKIT_API_KEY,
        "sub": identity,
        "nbf": int(time.time()) - 10,
        "exp": int(expires.timestamp()),
        "video": grant,
    }
    return _sign(claims)


def _control(operation: Literal["CreateRoom", "DeleteRoom"], payload: dict[str, str | int]) -> int:
    target = urlsplit(settings.LIVEKIT_HOST)
    if target.hostname is None or target.scheme not in ("http", "https"):
        raise ValueError("Invalid LiveKit host")
    connector = HTTPSConnection if target.scheme == "https" else HTTPConnection
    connection = connector(target.hostname, target.port, timeout=3)
    claims = {
        "iss": settings.LIVEKIT_API_KEY,
        "exp": int(time.time()) + 60,
        "video": {"roomCreate": True},
    }
    try:
        connection.request(
            "POST",
            f"{target.path.rstrip('/')}/twirp/livekit.RoomService/{operation}",
            json.dumps(payload),
            headers={
                "Authorization": f"Bearer {_sign(claims)}",
                "Content-Type": "application/json",
            },
        )
        return connection.getresponse().status
    finally:
        connection.close()


def ensure_room(room: UUID, *, capacity: int | None = None) -> None:
    """Create a room, or reuse LiveKit's existing room with this name."""
    try:
        payload: dict[str, str | int] = {"name": str(room)}
        if capacity is not None:
            payload["max_participants"] = capacity
        status = _control("CreateRoom", payload)
    except (OSError, HTTPException, ValueError) as error:
        raise RoomUnavailableError from error
    if status != 200:
        raise RoomUnavailableError


def end_room(room: UUID) -> bool:
    """Disconnect a room. Return whether LiveKit confirmed it is absent."""
    try:
        status = _control("DeleteRoom", {"room": str(room)})
    except (OSError, HTTPException, ValueError):
        log.warning("livekit unreachable room=%s", room)
        return False
    if status in (200, 404):
        return True
    log.warning("livekit delete room failed room=%s status=%s", room, status)
    return False


@transaction.atomic
def provision(room: UUID, closes: datetime, *, capacity: int | None = None) -> None:
    scheduled, _ = VideoRoom.objects.select_for_update().get_or_create(
        pk=room, defaults={"closes_at": closes}
    )
    if scheduled.closed_at is not None or scheduled.closes_at <= timezone.now():
        raise WrongStateError
    if capacity is None:
        ensure_room(room)
    else:
        ensure_room(room, capacity=capacity)


@transaction.atomic
def close_when_due(room: UUID) -> None:
    scheduled = VideoRoom.objects.select_for_update().filter(pk=room).first()
    if scheduled is None:
        end_room(room)
        return
    if scheduled.closed_at is not None or scheduled.closes_at > timezone.now():
        return
    if end_room(room):
        scheduled.closed_at = timezone.now()
        scheduled.save(update_fields=["closed_at"])


def close_after_commit(room: UUID) -> None:
    VideoRoom.objects.filter(pk=room, closed_at=None).update(
        closes_at=Least("closes_at", timezone.now())
    )
    transaction.on_commit(lambda: close_when_due(room))


def close_overdue() -> None:
    """Retry outstanding control requests and remove older closed records."""
    now = timezone.now()
    due = VideoRoom.objects.filter(closed_at=None, closes_at__lte=now)
    for identity in list(due.order_by("closes_at", "pk").values_list("pk", flat=True)[:50]):
        close_when_due(identity)
    VideoRoom.objects.filter(closed_at__lt=now - timedelta(days=1)).delete()
