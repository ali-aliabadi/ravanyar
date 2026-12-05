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
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any
from uuid import UUID

from django.conf import settings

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


def token(identity: str, room: UUID, expires: datetime) -> str:
    """Join `room` as `identity` until `expires`. The assistant only listens."""
    listener = identity == "assistant"
    grant = {
        "room": str(room),
        "roomJoin": True,
        "canPublish": not listener,
        "canPublishData": False,
        "canSubscribe": True,
    }
    claims = {
        "iss": settings.LIVEKIT_API_KEY,
        "sub": identity,
        "nbf": int(time.time()) - 10,
        "exp": int(expires.timestamp()),
        "video": grant,
    }
    return _sign(claims)


def end_room(room: UUID) -> None:
    """Close a cancelled or moved session's room. Best effort: tokens expire anyway."""
    claims = {
        "iss": settings.LIVEKIT_API_KEY,
        "exp": int(time.time()) + 60,
        "video": {"roomCreate": True},  # DeleteRoom's permission
    }
    request = urllib.request.Request(  # noqa: S310  # the host is our own setting
        f"{settings.LIVEKIT_HOST}/twirp/livekit.RoomService/DeleteRoom",
        data=json.dumps({"room": str(room)}).encode(),
        headers={"Authorization": f"Bearer {_sign(claims)}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=3):  # noqa: S310
            pass
    except urllib.error.HTTPError as error:
        if error.code != 404:  # no room: nobody had joined
            log.warning("livekit delete room failed booking=%s status=%s", room, error.code)
    except OSError:
        log.warning("livekit unreachable booking=%s", room)
