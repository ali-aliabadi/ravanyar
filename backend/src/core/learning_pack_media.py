"""Versioned original practice media shipped with the app."""

import io
import wave
from array import array
from functools import lru_cache
from math import pi, sin
from pathlib import Path
from uuid import UUID

from django.http import HttpResponse

from core.crypto import blind_index
from core.errors import NotFoundError
from core.models.learning_pack import PackAudio, PackVideo

RATE = 16_000
CLIPS: dict[str, tuple[int, tuple[int, ...]]] = {
    PackAudio.LISTENING_CUES: (12, (0, 3, 6, 9)),
    PackAudio.LISTENING_PAUSES: (18, (0, 5, 10, 15)),
}


@lru_cache(maxsize=len(CLIPS))
def _wave(identity: str) -> bytes:
    clip = CLIPS.get(identity)
    if clip is None:
        raise NotFoundError
    seconds, cues = clip
    length = RATE // 5
    tone = array(
        "h",
        (
            round(3500 * sin(pi * n / length) ** 2 * sin(2 * pi * 392 * n / RATE))
            for n in range(length)
        ),
    )
    samples = array("h", [0]) * (seconds * RATE)
    for cue in cues:
        start = cue * RATE
        samples[start : start + length] = tone
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(samples)
    return output.getvalue()


def _private_response(content: bytes, content_type: str) -> HttpResponse:
    return HttpResponse(
        content,
        content_type=content_type,
        headers={
            "Cache-Control": "private, no-store",
            "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
        },
    )


def audio_response(identity: str | None) -> HttpResponse:
    if not identity:
        raise NotFoundError
    return _private_response(_wave(identity), "audio/wav")


@lru_cache(maxsize=1)
def _visual_cues() -> bytes:
    return (Path(__file__).with_name("learning_media") / "visual-cues-v1.mp4").read_bytes()


def video_response(identity: str | None) -> HttpResponse:
    if identity != PackVideo.VISUAL_CUES:
        raise NotFoundError
    return _private_response(_visual_cues(), "video/mp4")


def learner_video_response(
    identity: str | None, *, account_id: UUID, reference: UUID, edition: int
) -> HttpResponse:
    response = video_response(identity)
    code = blind_index(f"learning-pack-video-copy:{account_id}:{reference}:{edition}")[:24]
    response["X-Ravanyar-Video-Code"] = f"RVV-{code}"
    return response


def worksheet_response(
    text: str | None, allowed: bool, *, account_id: UUID, reference: UUID, edition: int
) -> HttpResponse:
    if not allowed or not text:
        raise NotFoundError
    code = blind_index(f"learning-pack-worksheet-copy:{account_id}:{reference}:{edition}")[:24]
    content = f"{text}\n\nRavanyar RV-{code}\n"
    response = _private_response(content.encode(), "text/plain; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="worksheet.txt"'
    return response
