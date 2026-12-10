import asyncio
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from django.utils import timezone
from livekit import rtc

from core import assistant, notes, rooms
from core.management.commands import session_assistant as worker

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("ending", ["deadline", "withdrawal", "connection_error"])
def test_call_end_handles_in_flight_transcription(
    monkeypatch: pytest.MonkeyPatch, ending: str
) -> None:
    async def run() -> None:
        now = datetime(2026, 1, 1, tzinfo=UTC)
        closes = now + timedelta(minutes=1)
        started = asyncio.Event()
        release = asyncio.Event()
        permitted = True
        booking_id = uuid4()
        activity: list[str] = []
        closed_tracks: set[str] = set()

        class FakeRoom:
            def __init__(self) -> None:
                self.remote_participants = {"client": SimpleNamespace(identity="client")}

            @staticmethod
            def on(event: str) -> Callable[[Callable[..., None]], Callable[..., None]]:
                assert event == "track_subscribed"

                def register(callback: Callable[..., None]) -> Callable[..., None]:
                    for speaker in ("client", "therapist"):
                        track = SimpleNamespace(kind=rtc.TrackKind.KIND_AUDIO, speaker=speaker)
                        callback(track, None, SimpleNamespace(identity=speaker))
                    return callback

                return register

            async def connect(self, _url: str, _token: str) -> None:
                nonlocal now, permitted
                await started.wait()
                permitted = ending != "withdrawal"
                if ending == "connection_error":
                    raise ConnectionError("synthetic connection failure")
                if ending == "deadline":
                    now = closes

            async def disconnect(self) -> None:
                activity.append("left room")
                release.set()

        async def frames(
            track: SimpleNamespace, **_kwargs: object
        ) -> AsyncIterator[SimpleNamespace]:
            size = 4 if track.speaker == "client" else 2
            try:
                yield SimpleNamespace(frame=SimpleNamespace(data=b"\0" * size))
            finally:
                closed_tracks.add(track.speaker)

        async def transcribe(identity: UUID, speaker: str, pcm: bytes, _offset: int) -> bool:
            assert identity == booking_id
            if speaker == "therapist":
                assert len(pcm) == 2
                activity.append("remainder recorded")
                return True
            assert speaker == "client" and len(pcm) == 4
            activity.append("request started")
            started.set()
            await release.wait()
            if ending != "deadline":
                return False
            activity.append("segment recorded")
            return True

        monkeypatch.setattr(rtc, "Room", FakeRoom)
        monkeypatch.setattr(rtc, "AudioStream", frames)
        monkeypatch.setattr(notes, "start", lambda _: None)
        monkeypatch.setattr(rooms, "token", lambda *_: "fixture")
        monkeypatch.setattr(timezone, "now", lambda: now)
        monkeypatch.setattr(assistant, "PIECE_BYTES", 4)
        monkeypatch.setattr(assistant, "allowed", lambda _: permitted)
        monkeypatch.setattr(assistant, "finish", lambda _: activity.append("drafted note"))
        monkeypatch.setattr(worker, "_hear", transcribe)
        listening = asyncio.wait_for(worker.listen(booking_id, closes), timeout=1)
        if ending == "connection_error":
            with pytest.raises(ConnectionError, match="synthetic connection failure"):
                await listening
        else:
            await listening

        expected = ["request started", "left room"]
        if ending == "deadline":
            expected += ["segment recorded", "remainder recorded", "drafted note"]
        assert activity == expected
        assert closed_tracks == {"client", "therapist"}

    asyncio.run(run())
