"""Versioned original sound cues shipped with the app, with no recorded voices."""

import io
import wave
from array import array
from functools import lru_cache
from math import pi, sin

from django.http import HttpResponse

from core.errors import NotFoundError
from core.models.learning_pack import PackAudio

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


def response(identity: str | None) -> HttpResponse:
    if not identity:
        raise NotFoundError
    return HttpResponse(
        _wave(identity),
        content_type="audio/wav",
        headers={
            "Cache-Control": "private, no-store",
            "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
        },
    )
