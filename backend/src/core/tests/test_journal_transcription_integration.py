from base64 import b64encode
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.utils import timezone

from core import gemini, journal_transcription
from core.models import JournalTranscriptionConsent
from core.tests.conftest import bearer, make_phone
from core.tests.test_journal_audio_integration import AP, OGG, WEBM

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
OWNER = make_phone(813)
OTHER = make_phone(814)
VERSION = {"version": journal_transcription.VERSION}


@pytest.fixture
def staging_transcription() -> Iterator[None]:
    with override_settings(
        PRELAUNCH=True,
        VOICE_JOURNAL_UPLOADS=True,
        TEST_PHONES=frozenset({OWNER, OTHER}),
        TEST_CODE="394626",
    ):
        yield


@pytest.mark.parametrize(("clip", "media"), [(OGG, "audio/ogg"), (WEBM, "audio/webm")])
def test_transcription_is_a_private_single_use_draft(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
    staging_transcription: None,
    clip: bytes,
    media: str,
) -> None:
    app = Client()
    owner, other = bearer(sign_in(OWNER)), bearer(sign_in(OTHER))
    added = app.post(AP, {"audio": SimpleUploadedFile("recording", clip)}, **owner)
    entry = f"/api/me/journal/{added.json()['id']}"
    consent = f"{entry}/transcription"
    assert app.get(AP, **owner).json()["transcription_version"] == VERSION["version"]
    assert app.post(consent, {"version": "outdated"}, JSON, **owner).status_code == 422
    assert app.post(consent, VERSION, JSON, **other).status_code == 404
    created = app.post(consent, VERSION, JSON, **owner)
    assert created.status_code == 201
    path = f"{consent}/{created.json()['id']}"
    calls: list[list[dict[str, Any]]] = []

    def provider(parts: list[dict[str, Any]], *, timeout: int) -> str:
        assert timeout == 30
        calls.append(parts)
        return "Invented private transcription"

    monkeypatch.setattr("core.gemini._generate", provider)
    assert app.post(path, **other).status_code == 404
    assert app.delete(path, **other).status_code == 404
    generated = app.post(path, **owner)
    assert generated.status_code == 200 and generated["Cache-Control"] == "no-store"
    assert generated.json() == {"body": "Invented private transcription"}
    assert app.post(path, **owner).status_code == 409
    assert app.get(entry, **owner).json()["body"] == ""
    assert calls == [
        [
            {"text": gemini.JOURNAL_TRANSCRIBE},
            {"inline_data": {"mime_type": media, "data": b64encode(clip).decode()}},
        ],
    ]
    stored = JournalTranscriptionConsent.objects.get(pk=created.json()["id"])
    assert stored.version == VERSION["version"] and stored.given_at and stored.used_at
    assert app.delete(entry, **owner).status_code == 204
    assert not JournalTranscriptionConsent.objects.filter(pk=stored.pk).exists()


def test_cancel_expiry_and_staging_gate_stop_transcription(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
    staging_transcription: None,
) -> None:
    app = Client()
    owner = bearer(sign_in(OWNER))
    added = app.post(AP, {"audio": SimpleUploadedFile("clip.ogg", OGG)}, **owner)
    entry = f"/api/me/journal/{added.json()['id']}"
    consent = f"{entry}/transcription"
    grant = app.post(consent, VERSION, JSON, **owner).json()["id"]
    path = f"{consent}/{grant}"

    def unused_provider(*_args: object) -> str:
        pytest.fail("No audio should be sent")

    monkeypatch.setattr("core.gemini.transcribe_journal", unused_provider)
    with override_settings(PRELAUNCH=False):
        assert "transcription_version" not in app.get(AP, **owner).json()
        assert app.post(consent, VERSION, JSON, **owner).status_code == 403
        assert app.post(path, **owner).status_code == 403
    with override_settings(TEST_PHONES=frozenset()):
        assert app.post(path, **owner).status_code == 403
    assert app.delete(path, **owner).status_code == 204
    assert app.post(path, **owner).status_code == 409

    expired = app.post(consent, VERSION, JSON, **owner).json()["id"]
    JournalTranscriptionConsent.objects.filter(pk=expired).update(
        given_at=timezone.now() - timedelta(minutes=6)
    )
    assert app.post(f"{consent}/{expired}", **owner).status_code == 409

    current = app.post(consent, VERSION, JSON, **owner).json()["id"]
    current_path = f"{consent}/{current}"

    def cancel_during_provider(_media: str, _clip: bytes) -> str:
        assert app.delete(current_path, **owner).status_code == 204
        return "Discarded private draft"

    monkeypatch.setattr("core.gemini.transcribe_journal", cancel_during_provider)
    canceled = app.post(current_path, **owner)
    assert canceled.status_code == 409 and canceled.json() == {"detail": "wrong_state"}
    assert app.get(entry, **owner).json()["body"] == ""

    failed = app.post(consent, VERSION, JSON, **owner).json()["id"]

    def unavailable_provider(_media: str, _clip: bytes) -> str:
        raise gemini.GeminiError

    monkeypatch.setattr("core.gemini.transcribe_journal", unavailable_provider)
    unavailable = app.post(f"{consent}/{failed}", **owner)
    assert unavailable.status_code == 503
    assert unavailable.json() == {"detail": "transcription_unavailable"}
    assert app.post(f"{consent}/{failed}", **owner).status_code == 409
