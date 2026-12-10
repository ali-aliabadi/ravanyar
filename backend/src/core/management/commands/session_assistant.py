"""The note-taking assistant: `manage.py session_assistant` (SPEC-0005). Runs forever.

Every 30 seconds it joins the calls where both people agreed to an AI summary, listens to
each person's audio, and hands five-minute pieces to `core.assistant`. It publishes nothing
and says nothing. Audio lives in memory only. The work itself is in `core.assistant`; this
is the LiveKit glue, checked by hand on the local stack.
"""

import asyncio
import contextlib
import logging
import time
from datetime import datetime
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from livekit import rtc

from core import assistant, gemini, notes, rooms
from core.booking import CLOSES

log = logging.getLogger(__name__)
LOOK_EVERY = 30  # seconds between looks for calls to join
EMPTY_FOR = 300  # seconds with neither person in the room before the session counts as over


async def _hear(booking_id: UUID, speaker: str, pcm: bytes, offset: int) -> bool:
    return await asyncio.to_thread(assistant.hear, booking_id, speaker, pcm, offset)


async def listen(booking_id: UUID, closes: datetime) -> None:
    await asyncio.to_thread(notes.start, booking_id)
    if not await asyncio.to_thread(assistant.allowed, booking_id):
        return
    room = rtc.Room()
    began = time.monotonic()
    pending: dict[str, tuple[int, bytearray]] = {}  # speaker -> (offset, pcm)
    stop = asyncio.Event()
    captures: list[asyncio.Task[None]] = []
    transcriptions: set[asyncio.Task[bool]] = set()

    async def capture(track: rtc.Track, speaker: str) -> None:
        stream = rtc.AudioStream(track, sample_rate=assistant.RATE, num_channels=1)
        async with contextlib.aclosing(stream):
            async for event in stream:
                offset, pcm = pending.setdefault(
                    speaker, (int(time.monotonic() - began), bytearray())
                )
                pcm += bytes(event.frame.data)
                if len(pcm) < assistant.PIECE_BYTES:
                    continue
                del pending[speaker]
                piece = asyncio.create_task(_hear(booking_id, speaker, bytes(pcm), offset))
                transcriptions.add(piece)
                try:
                    # Ending capture must not discard a segment already being transcribed.
                    recorded = await asyncio.shield(piece)
                finally:
                    if piece.done():
                        transcriptions.discard(piece)
                if not recorded:
                    stop.set()
                    return

    @room.on("track_subscribed")
    def _on_track(track: rtc.Track, _pub: Any, participant: rtc.RemoteParticipant) -> None:
        if track.kind == rtc.TrackKind.KIND_AUDIO and participant.identity in assistant.SPEAKERS:
            captures.append(asyncio.create_task(capture(track, participant.identity)))

    url = settings.LIVEKIT_HOST.replace("http", "ws", 1)
    try:
        try:
            await room.connect(url, rooms.token("assistant", booking_id, closes))
            empty_since = time.monotonic()
            while not stop.is_set() and timezone.now() < closes:
                if any(p.identity in assistant.SPEAKERS for p in room.remote_participants.values()):
                    empty_since = time.monotonic()
                elif time.monotonic() - empty_since > EMPTY_FOR:
                    break
                if not await asyncio.to_thread(assistant.allowed, booking_id):
                    stop.set()
                    break
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), timeout=5)
        finally:
            for task in captures:
                task.cancel()
            await asyncio.gather(*captures, return_exceptions=True)
            await room.disconnect()
        if stop.is_set() or not all(await asyncio.gather(*transcriptions)):
            return
        for speaker, (offset, pcm) in pending.items():
            if pcm and not await _hear(booking_id, speaker, bytes(pcm), offset):
                return
        await asyncio.to_thread(assistant.finish, booking_id)
    finally:
        for transcription in transcriptions:
            if not transcription.done():
                transcription.cancel()
        await asyncio.gather(*transcriptions, return_exceptions=True)


async def run() -> None:
    active: dict[UUID, asyncio.Task[None]] = {}
    while True:
        for booking in await asyncio.to_thread(notes.rooms_to_join):
            if booking.pk not in active or active[booking.pk].done():
                closes = booking.slot.start_at + CLOSES
                active[booking.pk] = asyncio.create_task(listen(booking.pk, closes))
                log.info("assistant joins booking=%s", booking.pk)
        for booking_id, task in list(active.items()):
            if task.done():
                if task.exception() is not None:
                    log.warning("assistant failed booking=%s", booking_id)
                del active[booking_id]
        await asyncio.sleep(LOOK_EVERY)


class Command(BaseCommand):
    help = "Join consented session calls, take notes through Gemini, and draft summaries."

    def handle(self, *args: Any, **options: Any) -> None:
        if not gemini.enabled():
            self.stdout.write("Gemini is disabled outside configured pre-launch tests")
        asyncio.run(run())
