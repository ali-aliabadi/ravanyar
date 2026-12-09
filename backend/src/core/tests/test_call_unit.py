"""SPEC-0005: LiveKit tokens, Gemini requests, and the assistant's pure helpers."""

import base64
import hashlib
import hmac
import io
import json
import wave
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from django.conf import settings

from core import assistant, gemini, rooms
from core.errors import RoomUnavailableError

pytestmark = pytest.mark.unit


def _unb64(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def test_livekit_token() -> None:
    room, expires = uuid4(), datetime.now(UTC) + timedelta(hours=1)
    token = rooms.token("client", room, expires)
    header, body, mac = token.split(".")
    signed = f"{header}.{body}".encode()
    good = hmac.new(settings.LIVEKIT_API_SECRET.encode(), signed, hashlib.sha256).digest()
    assert hmac.compare_digest(_unb64(mac), good)
    assert json.loads(_unb64(header)) == {"alg": "HS256", "typ": "JWT"}
    claims = json.loads(_unb64(body))
    assert (claims["sub"], claims["video"]["room"], claims["exp"]) == (
        "client",
        str(room),
        int(expires.timestamp()),
    )
    assert claims["video"]["canPublish"] and set(claims) == {"iss", "sub", "nbf", "exp", "video"}
    assert "roomCreate" not in claims["video"]
    listener = json.loads(_unb64(rooms.token("assistant", room, expires).split(".")[1]))
    assert not listener["video"]["canPublish"]  # the assistant never speaks


def test_livekit_room_control_uses_an_opaque_id_and_fixed_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "LIVEKIT_HOST", "http://media.example:7880")
    calls: list[tuple[str, dict[str, str]]] = []
    statuses = iter((200, 404, 302))

    class Connection:
        def __init__(self, host: str, port: int, timeout: int) -> None:
            assert (host, port, timeout) == ("media.example", 7880, 3)

        def request(self, method: str, path: str, body: str, headers: dict[str, str]) -> None:
            assert method == "POST"
            claims = json.loads(_unb64(headers["Authorization"].split(".")[1]))
            assert claims["video"] == {"roomCreate": True} and "sub" not in claims
            calls.append((path, json.loads(body)))

        def getresponse(self) -> SimpleNamespace:
            return SimpleNamespace(status=next(statuses))

        def close(self) -> None:
            pass

    monkeypatch.setattr(rooms, "HTTPConnection", Connection)
    room = uuid4()
    rooms.ensure_room(room)
    assert rooms.end_room(room)
    with pytest.raises(RoomUnavailableError):
        rooms.ensure_room(room)
    assert calls == [
        ("/twirp/livekit.RoomService/CreateRoom", {"name": str(room)}),
        ("/twirp/livekit.RoomService/DeleteRoom", {"room": str(room)}),
        ("/twirp/livekit.RoomService/CreateRoom", {"name": str(room)}),
    ]


def test_transcribe_and_structured_summary_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "PRELAUNCH", True)
    sent: dict[str, Any] = {}

    class Answer(io.BytesIO):
        def __enter__(self) -> "Answer":
            return self

        def __exit__(self, *_: object) -> None:
            pass

    def urlopen(request: Any, timeout: float) -> Answer:
        sent.update(url=request.full_url, key=request.get_header("X-goog-api-key"))
        sent["body"] = json.loads(request.data)
        text = " [00:01] سلام "
        if "generationConfig" in sent["body"]:
            text = json.dumps({"summary": "خلاصهٔ ساختگی", "follow_up_quote": ""})
        reply = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        return Answer(json.dumps(reply).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    assert gemini.transcribe(b"RIFF") == "[00:01] سلام"
    assert sent["url"].endswith(f"/models/{settings.GEMINI_MODEL}:generateContent")
    assert sent["key"] == settings.GEMINI_API_KEY
    parts = sent["body"]["contents"][0]["parts"]
    assert parts[0] == {"text": gemini.TRANSCRIBE}  # a fixed instruction, nothing about anyone
    assert parts[1]["inline_data"] == {"mime_type": "audio/wav", "data": "UklGRg=="}
    assert len(parts) == 2
    draft = gemini.summarise("[00:01] درمانگر: سلام")
    assert draft.summary == "خلاصهٔ ساختگی" and draft.follow_up_quote == ""
    assert sent["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert sent["body"]["generationConfig"]["responseJsonSchema"]["required"] == [
        "summary",
        "follow_up_quote",
    ]


def test_gemini_refuses_live_clinical_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "PRELAUNCH", False)

    def fail(*args: object, **kwargs: object) -> None:
        pytest.fail("Gemini must not start an HTTP request outside pre-launch")

    monkeypatch.setattr("urllib.request.urlopen", fail)
    with pytest.raises(gemini.GeminiError):
        gemini.transcribe(b"RIFF")


def test_follow_up_requires_a_verbatim_therapist_line() -> None:
    transcript = (
        "[00:00:02] مراجع: این جملهٔ مراجع است\n[00:00:03] درمانگر: جلسهٔ بعد دوباره مرور می‌کنیم."
    )
    assert assistant.follow_up_quote("جلسهٔ بعد دوباره مرور می‌کنیم.", transcript) is not None
    assert assistant.follow_up_quote("این جملهٔ مراجع است", transcript) is None
    assert assistant.follow_up_quote("مرور می‌کنیم.", transcript) is None
    assert assistant.follow_up_quote("", transcript) is None


def test_invalid_summary_format_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gemini, "_generate", lambda parts, **kwargs: '{"summary": "نمونه"}')
    with pytest.raises(gemini.GeminiError):
        gemini.summarise("متن ساختگی")


def test_lines_move_to_the_session_clock() -> None:
    text = "[00:05] سلام\n[01:10] خوبم\n\nبدون زمان"
    assert assistant.lines(text, "client", 600) == [
        "[00:10:05] مراجع: سلام",
        "[00:11:10] مراجع: خوبم",
        "[00:10:00] مراجع: بدون زمان",
    ]


def test_wav_is_16khz_mono() -> None:
    with wave.open(io.BytesIO(assistant.to_wav(b"\0\0" * 160))) as w:
        assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (16_000, 1, 160)
