"""SPEC-0005: the optional AI summary: consent, the assistant's pieces, the therapist's
confirmation, and what is deleted when."""

import json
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
from core.models import AccessLog, Account, Purpose, SessionAiConsent, SessionNote, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("livekit_rooms"),
]
JSON = "application/json"
AI = {"document": "session_ai", "version": settings.OPTIONAL_CONSENTS["session_ai"]}
SAID = "[00:02] حالم بهتر است"  # an invented line
QUOTE = "حالم بهتر است"


@pytest.fixture(autouse=True)
def allowlisted_test_phones(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "PRELAUNCH", True)
    monkeypatch.setattr(settings, "TEST_PHONES", frozenset(make_phone(n) for n in range(820, 894)))
    monkeypatch.setattr(settings, "TEST_CODE", "234567")


def agree(*tokens: str) -> None:
    for token in tokens:
        assert post("/api/me/consents", token, AI).status_code == 201


def booking_consent(booking_id: str, token: str, enabled: bool, version: str | None = None) -> Any:
    return Client().put(
        f"/api/bookings/{booking_id}/ai-consent",
        {"enabled": enabled, "version": version},
        JSON,
        **bearer(token),
    )


def agree_to_booking(booking_id: str, *tokens: str) -> None:
    agree(*tokens)
    for token in tokens:
        assert booking_consent(booking_id, token, True, AI["version"]).status_code == 200


@pytest.fixture
def fake_gemini(monkeypatch: pytest.MonkeyPatch) -> list[list[dict[str, Any]]]:
    """Every request Gemini would get; answers a transcript line or a summary."""
    asked: list[list[dict[str, Any]]] = []

    def generate(parts: list[dict[str, Any]], *, json_schema: dict[str, Any] | None = None) -> str:
        asked.append(parts)
        if json_schema is not None:
            return json.dumps({"summary": "خلاصهٔ پیش‌نویس", "follow_up_quote": QUOTE})
        return SAID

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
    assert booking_consent(booking_id, client, True, AI["version"]).status_code == 409
    agree(client, therapist)
    assert notes.rooms_to_join() == []
    assert get(f"/api/bookings/{booking_id}/call", client).json()["assistant"] is False
    assert booking_consent(booking_id, client, True, "old-version").status_code == 422
    assert booking_consent(booking_id, client, True, AI["version"]).status_code == 200
    assert notes.rooms_to_join() == []
    assert booking_consent(booking_id, therapist, True, AI["version"]).status_code == 200
    assert [str(b.pk) for b in notes.rooms_to_join()] == [booking_id]
    assert get(f"/api/bookings/{booking_id}/call", therapist).json()["assistant"] is True
    outsider = sign_in(make_phone(887))
    assert get(f"/api/bookings/{booking_id}/ai-consent", outsider).status_code == 404
    assert booking_consent(booking_id, outsider, False).status_code == 404


def test_gemini_assistant_requires_synthetic_test_accounts(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, booking_id = session(sign_in, 844, timedelta(minutes=5))
    agree(client, therapist)
    assert booking_consent(booking_id, client, True, AI["version"]).status_code == 200
    assert booking_consent(booking_id, therapist, True, AI["version"]).status_code == 200
    assert notes.rooms_to_join() == []
    assert get(f"/api/bookings/{booking_id}/call", client).json()["assistant"] is True
    with monkeypatch.context() as demo:
        demo.setattr(settings, "TEST_PHONES", frozenset({make_phone(844)}))
        assert notes.rooms_to_join() == []
        assert get(f"/api/bookings/{booking_id}/call", client).json()["assistant"] is False
    monkeypatch.setattr(settings, "PRELAUNCH", False)
    assert notes.rooms_to_join() == []
    assert get(f"/api/bookings/{booking_id}/call", client).json()["assistant"] is False


def test_booking_withdrawal_erases_the_note_and_prevents_restart(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 888, timedelta(minutes=5))
    agree_to_booking(booking_id, client, therapist)
    pk = listened(booking_id)
    receipt = booking_consent(booking_id, client, False)
    assert receipt.status_code == 200 and receipt["Cache-Control"] == "no-store"
    assert receipt.json() == {"version": AI["version"], "active": False, "can_enable": False}
    assert not SessionNote.objects.filter(pk=pk).exists()
    assert SessionAiConsent.objects.filter(booking_id=pk, withdrawn_at__isnull=False).count() == 1
    assert booking_consent(booking_id, client, True, AI["version"]).status_code == 409
    assert notes.rooms_to_join() == []
    assert get(f"/api/bookings/{booking_id}/call", client).status_code == 200


def test_gemini_retry_stops_after_booking_withdrawal(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, booking_id = session(sign_in, 890, timedelta(minutes=5))
    agree_to_booking(booking_id, client, therapist)
    pk = UUID(booking_id)
    notes.start(pk)
    requests = []

    def refuse(wav: bytes) -> str:
        requests.append(len(wav))
        assert booking_consent(booking_id, therapist, False).status_code == 200
        raise gemini.GeminiError

    monkeypatch.setattr("core.gemini.transcribe", refuse)
    monkeypatch.setattr("core.assistant.time.sleep", lambda _: None)
    assert not assistant.hear(pk, "client", b"\0\0" * 16, 0)
    assert len(requests) == 1


def test_transcript_is_ciphertext_and_sent_without_identifiers(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 824, timedelta(minutes=5))
    agree_to_booking(booking_id, client, therapist)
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
    agree_to_booking(booking_id, client, therapist)
    listened(booking_id)
    assert get(f"/api/bookings/{booking_id}/note", client).status_code == 404
    note = get(f"/api/bookings/{booking_id}/note", therapist).json()
    assert note["status"] == "drafted" and note["summary"] == "خلاصهٔ پیش‌نویس"
    assert note["draft_follow_up"] == QUOTE and "follow_up" not in note
    stored = SessionNote.objects.get(pk=UUID(booking_id))
    assert stored.draft_follow_up_ct is not None
    assert QUOTE.encode() not in bytes(stored.draft_follow_up_ct)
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
    agree_to_booking(booking_id, client, therapist)
    listened(booking_id)
    path = f"/api/bookings/{booking_id}/note"
    put = Client().put(path, {"summary": " ویرایش‌شده "}, JSON, **bearer(therapist))
    assert put.status_code == 204
    confirmed = get(path, client)
    assert confirmed["Cache-Control"] == "no-store"
    assert confirmed.json()["summary"] == "ویرایش‌شده"
    assert "follow_up" not in confirmed.json() and "draft_follow_up" not in confirmed.json()
    assert SessionNote.objects.get().draft_follow_up_ct is None
    assert SessionNote.objects.get().transcript_ct == []
    assert get(path, therapist).json()["transcript"] == ""
    assert get("/api/me/bookings", client).json()[0]["summary"] is True
    assert Client().delete(path, **bearer(therapist)).status_code == 409


def test_therapist_can_confirm_their_edited_follow_up(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 868, timedelta(minutes=5))
    agree_to_booking(booking_id, client, therapist)
    listened(booking_id)
    path = f"/api/bookings/{booking_id}/note"
    revised = "موضوع پیگیری پس از بازبینی درمانگر"
    put = Client().put(
        path, {"summary": "خلاصهٔ بررسی‌شده", "follow_up": revised}, JSON, **bearer(therapist)
    )
    assert put.status_code == 204
    client_note = get(path, client).json()
    assert client_note["follow_up"] == revised and "draft_follow_up" not in client_note
    assert SessionNote.objects.get(pk=UUID(booking_id)).draft_follow_up_ct is None


def test_discard_erases_draft_without_restarting_assistant(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 884, timedelta(minutes=5))
    unrelated = sign_in(make_phone(886), role="therapist")
    agree_to_booking(booking_id, client, therapist)
    pk = listened(booking_id)
    path = f"/api/bookings/{booking_id}/note"
    app = Client()
    assert app.delete(path, **bearer(client)).status_code == 403
    assert app.delete(path, **bearer(unrelated)).status_code == 404
    assert app.delete(path, **bearer(therapist)).status_code == 204
    assert app.delete(path, **bearer(therapist)).status_code == 204
    entry = SessionNote.objects.get(pk=pk)
    assert entry.summary_ct is None and entry.draft_follow_up_ct is None
    assert entry.transcript_ct == []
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
    agree_to_booking(booking_id, client, therapist)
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
    agree_to_booking(booking_id, client, therapist)
    listened(booking_id)
    assert notes.expire() == 0
    Slot.objects.update(start_at=timezone.now() - timedelta(days=15))
    assert notes.expire() == 1


def test_notes_are_private_to_the_pair(
    sign_in: Callable[..., str], fake_gemini: list[list[dict[str, Any]]]
) -> None:
    therapist, client, booking_id = session(sign_in, 834, timedelta(minutes=5))
    agree_to_booking(booking_id, client, therapist)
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
    agree_to_booking(booking_id, client, therapist)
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
    agree_to_booking(booking_id, client, therapist)
    listened(booking_id)
    Client().delete("/api/me", **bearer(client))
    assert not SessionNote.objects.exists()
    assert Account.objects.get(role="client").wrapped_key is None


def test_demo_note_is_for_ended_test_appointments_and_never_uses_audio(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, identity = session(sign_in, 880, timedelta(hours=-3))
    _, outsider, _ = session(sign_in, 882, timedelta(hours=-3))
    incomplete_therapist, _, upcoming = session(sign_in, 884, timedelta(hours=1))
    ordinary_therapist, _, ordinary = session(sign_in, 894, timedelta(hours=-3))
    path = f"/api/bookings/{identity}/note"
    manual = "/api/therapist/notes/manual"

    def provider_unexpected(*args: object, **kwargs: object) -> str:
        pytest.fail("The demo uses only fictional text")

    monkeypatch.setattr(gemini, "transcribe", provider_unexpected)
    monkeypatch.setattr(gemini, "summarise", provider_unexpected)
    assert get(manual, therapist).json()[0]["demo_available"] is True
    assert post(f"{path}/demo", outsider).status_code == 403
    assert post(f"/api/bookings/{upcoming}/note/demo", incomplete_therapist).status_code == 409
    assert post(f"/api/bookings/{ordinary}/note/demo", ordinary_therapist).status_code == 409
    with pytest.MonkeyPatch.context() as launch:
        launch.setattr(settings, "PRELAUNCH", False)
        assert post(f"{path}/demo", therapist).status_code == 409
    assert post(f"{path}/demo", therapist).status_code == 204
    assert post(f"{path}/demo", therapist).status_code == 409
    staged = get(path, therapist)
    assert staged["Cache-Control"] == "no-store"
    assert staged.json()["status"] == "drafted" and staged.json()["demo"] is True
    assert staged.json()["transcript"]
    assert get(path, client).status_code == 404
    saved = Client().put(path, {"summary": "Edited synthetic example"}, JSON, **bearer(therapist))
    assert saved.status_code == 204
    confirmed = get(path, client).json()
    assert confirmed["summary"] == "Edited synthetic example" and confirmed["demo"] is True
    assert not SessionNote.objects.get(booking_id=identity).transcript_ct
