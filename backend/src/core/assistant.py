"""SPEC-0005: the note-taking assistant's work, minus the LiveKit glue (session_assistant).

Synchronous, so the worker runs it in a thread and tests call it directly. Each piece is one
speaker's five minutes: consent is checked again, Gemini writes it down with a timestamp per
line, and the lines are stored shifted to the session clock, so sorting merges both speakers
into one conversation.
"""

import io
import logging
import re
import time
import wave
from collections.abc import Callable
from uuid import UUID

from core import gemini, notes
from core.models import Booking, NoteStatus, SessionNote

log = logging.getLogger(__name__)
RATE = 16_000  # Hz, mono, 16-bit: what Gemini works at anyway
PIECE_SECONDS = 300
PIECE_BYTES = RATE * 2 * PIECE_SECONDS  # about 9.6 MB, under Gemini's 20 MB inline limit
SPEAKERS = {"client": "مراجع", "therapist": "درمانگر"}
TRIES = 3
_STAMP = re.compile(r"^\s*\[?(\d{1,2}):(\d{2})\]?\s*(.*)$")


def to_wav(pcm: bytes) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return out.getvalue()


def clock(seconds: int) -> str:
    return f"[{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}]"


def lines(text: str, speaker: str, offset: int) -> list[str]:
    """Gemini's `[mm:ss] sentence` lines, on the session clock and labelled."""
    out = []
    for raw in text.splitlines():
        match = _STAMP.match(raw)
        at, said = (int(match[1]) * 60 + int(match[2]), match[3]) if match else (0, raw.strip())
        if said:
            out.append(f"{clock(offset + at)} {SPEAKERS[speaker]}: {said}")
    return out


def allowed(booking_id: UUID) -> bool:
    """Both still agree, and the note was not dropped by a withdrawal."""
    booking = Booking.objects.select_related("client", "slot__therapist").get(pk=booking_id)
    listening = SessionNote.objects.filter(pk=booking_id, status=NoteStatus.LISTENING).exists()
    return listening and notes.assisted(booking)


def _ask[T, R](
    work: str, call: Callable[[T], R], arg: T, permitted: Callable[[], bool]
) -> R | None:
    for attempt in range(TRIES):
        if not permitted():
            return None
        try:
            return call(arg)
        except gemini.GeminiError:
            log.warning("gemini %s failed, try %s", work, attempt + 1)
            time.sleep(2**attempt)
    return None


def hear(booking_id: UUID, speaker: str, pcm: bytes, offset: int) -> bool:
    """One piece. False means stop listening: consent is gone or the note is."""
    if not allowed(booking_id):
        return False
    text = _ask("transcribe", gemini.transcribe, to_wav(pcm), lambda: allowed(booking_id))
    if not allowed(booking_id):
        return False
    said = (
        lines(text, speaker, offset)
        if text is not None
        else [f"{clock(offset)} {SPEAKERS[speaker]}: {notes.MISSING}"]
    )
    return notes.append(booking_id, "\n".join(said)) if said else True


def follow_up_quote(quote: str, transcript: str) -> str | None:
    if not 0 < len(quote) <= 1200:
        return None
    expected = f"{SPEAKERS['therapist']}: {quote}"
    if any(line.partition("] ")[2] == expected for line in transcript.splitlines()):
        return quote
    return None


def finish(booking_id: UUID) -> None:
    """The session is over: draft the summary, or drop a note where nothing was said."""
    if not allowed(booking_id):
        return
    transcript = notes.transcript_for_summary(booking_id)
    if not transcript:
        SessionNote.objects.filter(pk=booking_id, status=NoteStatus.LISTENING).delete()
        return
    draft = _ask("summary", gemini.summarise, transcript, lambda: allowed(booking_id))
    if allowed(booking_id):
        quote = follow_up_quote(draft.follow_up_quote, transcript) if draft else None
        notes.draft(booking_id, draft.summary if draft else "", draft_follow_up=quote)
