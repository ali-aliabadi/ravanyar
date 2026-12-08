"""SPEC-0005: the optional AI summary: consent, the assistant's pieces, the therapist's
confirmation, and what is deleted when."""

import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from django.conf import settings
from django.test import Client
from django.utils import timezone

from core import assistant, gemini, notes
from core.models import AccessLog, Account, Purpose, SessionNote, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
AI = {"document": "session_ai", "version": settings.OPTIONAL_CONSENTS["session_ai"]}
SAID = "[00:02] حالم بهتر است"  # an invented line


def agree(*tokens: str) -> None:
    for token in tokens:
        assert post("/api/me/consents", token, AI).status_code == 201


@pytest.fixture
def fake_gemini(monkeypatch: pytest.MonkeyPatch) -> list[list[dict[str, Any]]]:
    """Every request Gemini would get; answers a transcript line or a summary."""
    asked: list[list[dict[str, Any]]] = []

    def generate(parts: list[dict[str, Any]]) -> str:
        asked.append(parts)
        return "خلاصهٔ پیش‌نویس" if parts[0]["text"] == gemini.SUMMARISE else SAID

    monkeypatch.setattr("core.gemini._generate", generate)
    monkeypatch.setattr("core.assistant.time.sleep", lambda _: None)
    return asked


def listened(booking_id: str) -> UUID:
    """What the worker does for one session: join, one piece each, finish."""
    pk = UUID(booking_id)
    notes.start(pk)
    assert assistant.hear(pk, "client", b"\0\0" * 16, 0)
    assert assistant.hear(pk, "therapist", b"\0\0" * 16, 0)
    assistant.finish(pk)
    return pk


def test_session_ai_consent_is_optional(sign_in: Callable[..., str]) -> None:
    token = sign_in(make_phone(820))
    assert get("/api/me", token).status_code == 200  # not among the required consents
    agree(token)
    assert post("/api/me/consents/session_ai/withdraw", token).status_code == 204
    assert get("/api/me", token).status_code == 200
    old = {**AI, "version": "session-ai-0"}
    assert post("/api/me/consents", token, old).status_code == 422


def test_assistant_joins_only_with_both_consents(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 822, timedelta(minutes=5))
    agree(client)
    assert notes.rooms_to_join() == []
    assert get(f"/api/bookings/{booking_id}/call", client).json()["assistant"] is False
    agree(therapist)
    assert [str(b.pk) for b in notes.rooms_to_join()] == [booking_id]
    assert get(f"/api/bookings/{booking_id}/call", therapist).json()["assistant"] is True


def test_transcript_is_ciphertext_and_sent_without_identifiers(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 824, timedelta(minutes=5))
    agree(client, therapist)
    pk = UUID(booking_id)
    notes.start(pk)
    assert assistant.hear(pk, "client", b"\0\0" * 16, 60)
    stored = b"".join(bytes(p) for p in SessionNote.objects.get().transcript_ct)
    assert "حالم".encode() not in stored
    parts = fake_gemini[0]
    assert parts[0] == {"text": gemini.TRANSCRIBE} and len(parts) == 2
    assert booking_id not in str(parts) and "دکتر" not in str(parts)


def test_draft_is_for_the_therapist_only(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 826, timedelta(minutes=5))
    agree(client, therapist)
    listened(booking_id)
    assert get(f"/api/bookings/{booking_id}/note", client).status_code == 404
    note = get(f"/api/bookings/{booking_id}/note", therapist).json()
    assert note["status"] == "drafted" and note["summary"] == "خلاصهٔ پیش‌نویس"
    # Both speakers, one conversation on the session clock.
    assert note["transcript"].splitlines() == [
        "[00:00:02] درمانگر: حالم بهتر است",
        "[00:00:02] مراجع: حالم بهتر است",
    ]
    log = AccessLog.objects.filter(purpose=Purpose.SESSION_NOTE, decision="allowed")
    assert log.filter(actor__role="therapist").exists()
    assert [n["booking_id"] for n in get("/api/therapist/notes", therapist).json()] == [booking_id]


def test_confirm_shares_summary_and_drops_transcript(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 828, timedelta(minutes=5))
    agree(client, therapist)
    listened(booking_id)
    path = f"/api/bookings/{booking_id}/note"
    put = Client().put(path, {"summary": " ویرایش‌شده "}, JSON, **bearer(therapist))
    assert put.status_code == 204
    confirmed = get(path, client)
    assert confirmed["Cache-Control"] == "no-store"
    assert confirmed.json()["summary"] == "ویرایش‌شده"
    assert SessionNote.objects.get().transcript_ct == []
    assert get(path, therapist).json()["transcript"] == ""
    assert get("/api/me/bookings", client).json()[0]["summary"] is True
    assert Client().delete(path, **bearer(therapist)).status_code == 409


def test_discard_erases_draft_without_restarting_assistant(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 884, timedelta(minutes=5))
    unrelated = sign_in(make_phone(886), role="therapist")
    agree(client, therapist)
    pk = listened(booking_id)
    path = f"/api/bookings/{booking_id}/note"
    app = Client()
    assert app.delete(path, **bearer(client)).status_code == 403
    assert app.delete(path, **bearer(unrelated)).status_code == 404
    assert app.delete(path, **bearer(therapist)).status_code == 204
    assert app.delete(path, **bearer(therapist)).status_code == 204
    entry = SessionNote.objects.get(pk=pk)
    assert entry.summary_ct is None and entry.transcript_ct == []
    assert get(path, therapist).status_code == 404
    assert get(path, client).status_code == 404
    assert get("/api/therapist/notes", therapist).json() == []
    assert app.put(path, {"summary": "نمونه"}, JSON, **bearer(therapist)).status_code == 404
    assert post("/api/me/consents/session_ai/withdraw", client).status_code == 204
    agree(client)
    assert notes.rooms_to_join() == []
    Slot.objects.filter(bookings__pk=pk).update(start_at=timezone.now() - timedelta(days=15))
    assert notes.expire() == 1


def test_withdrawal_drops_unconfirmed(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 830, timedelta(minutes=5))
    agree(client, therapist)
    pk = UUID(booking_id)
    notes.start(pk)
    assert assistant.hear(pk, "client", b"\0\0" * 16, 0)
    post("/api/me/consents/session_ai/withdraw", therapist)
    assert not SessionNote.objects.exists()
    assert not assistant.allowed(pk)  # the worker leaves at its next look
    assert assistant.hear(pk, "client", b"\0\0" * 16, 300) is False
    assert len(fake_gemini) == 1  # nothing more went to Google


def test_unconfirmed_notes_expire(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 832, timedelta(minutes=5))
    agree(client, therapist)
    listened(booking_id)
    assert notes.expire() == 0
    Slot.objects.update(start_at=timezone.now() - timedelta(days=15))
    assert notes.expire() == 1


def test_notes_are_private_to_the_pair(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 834, timedelta(minutes=5))
    agree(client, therapist)
    listened(booking_id)
    other = sign_in(make_phone(836), role="therapist")
    stranger = sign_in(make_phone(837))
    path = f"/api/bookings/{booking_id}/note"
    assert get(path, other).status_code == 404
    assert get(path, stranger).status_code == 404
    confirm = Client().put(path, {"summary": "x"}, JSON, **bearer(other))
    assert confirm.status_code == 404


def test_failed_piece_is_retried_then_marked(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    therapist, client, booking_id = session(sign_in, 838, timedelta(minutes=5))
    agree(client, therapist)
    calls: list[int] = []

    def fail(parts: list[dict[str, Any]]) -> str:
        calls.append(1)
        raise gemini.GeminiError

    monkeypatch.setattr("core.gemini._generate", fail)
    monkeypatch.setattr("core.assistant.time.sleep", lambda _: None)
    caplog.set_level(logging.INFO)
    pk = UUID(booking_id)
    notes.start(pk)
    assert assistant.hear(pk, "client", b"\0\0" * 16, 0)
    assert len(calls) == assistant.TRIES
    assert notes.MISSING in notes.transcript_for_summary(pk)
    assert "gemini transcribe failed, try 3" in caplog.text  # the attempt, never the content


def test_deletion_removes_notes(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 840, timedelta(minutes=5))
    agree(client, therapist)
    listened(booking_id)
    Client().delete("/api/me", **bearer(client))
    assert not SessionNote.objects.exists()
    assert Account.objects.get(role="client").wrapped_key is None
