"""SPEC-0005: Google's Gemini API turns session speech into text and drafts a summary.

Clinical data leaves the app here, and only here, under both people's `session_ai` consent.
Requests carry the audio or text and a fixed instruction: no name, phone or id. Nothing here
logs a request or a response body. Plain HTTPS, no Google SDK (ADR 0007).
"""

import base64
import json
import logging
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

log = logging.getLogger(__name__)
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

TRANSCRIBE = (
    "این صدای یک نفر در بخشی از یک گفت‌وگوی فارسی است. دقیقاً همان چیزی را که گفته می‌شود "
    "بنویس، بدون توضیح، خلاصه یا اصلاح. هر جمله را در یک خط جدا بنویس و اول هر خط زمان شروع "
    "آن را در این صدا به شکل [mm:ss] بگذار، با رقم‌های انگلیسی. اگر سخنی شنیده نمی‌شود، هیچ "
    "چیز ننویس."
)
SUMMARISE = (
    "متن زیر گفت‌وگوی یک جلسهٔ مشاوره بین «مراجع» و «درمانگر» است. برای درمانگر یک "
    "پیش‌نویس خلاصهٔ کوتاه به فارسی بنویس، فقط با این سه بخش و هر کدام با عنوان خودش: "
    "«موضوعات مطرح‌شده»، «توافق و تمرین» و «موارد پیگیری». "
    "فقط آنچه در جلسه گفته شده را بنویس و چیزی اضافه نکن. تشخیص نده، برچسب بالینی نزن و "
    "درمان پیشنهاد نکن. این متن پیش‌نویس است و درمانگر آن را بازبینی می‌کند."
)


class GeminiError(Exception):
    """Unreachable, refused, rate-limited, or no text in the answer. Carries no content."""


def enabled() -> bool:
    return settings.PRELAUNCH and bool(settings.GEMINI_API_KEY)


def _generate(parts: list[dict[str, Any]]) -> str:
    if not enabled():
        raise GeminiError
    body = json.dumps({"contents": [{"role": "user", "parts": parts}]}).encode()
    request = urllib.request.Request(  # noqa: S310  # fixed https URL
        URL.format(model=settings.GEMINI_MODEL),
        data=body,
        headers={"x-goog-api-key": settings.GEMINI_API_KEY, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
            answer = json.loads(response.read())
    except urllib.error.HTTPError as error:
        log.warning("gemini status %s", error.code)
        raise GeminiError from None
    except (OSError, ValueError):
        log.warning("gemini unreachable")
        raise GeminiError from None
    try:
        candidate = answer["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in candidate).strip()
    except (KeyError, IndexError, TypeError):
        # A blocked answer has no content; silence can come back without parts either.
        return ""


def transcribe(wav: bytes) -> str:
    audio = {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}}
    return _generate([{"text": TRANSCRIBE}, audio])


def summarise(transcript: str) -> str:
    return _generate([{"text": SUMMARISE}, {"text": transcript}])
