from collections.abc import Callable

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings

from core.models import AccessLog, JournalEntry, Purpose
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
AP = "/api/me/journal/audio"
OGG = b"OggS\0" + b"\0" * 22 + b"OpusHead" + b"\0" * 12
WEBM = b"\x1a\x45\xdf\xa3\x9fwebm\x83A_OPUS" + b"\0" * 32


@pytest.mark.parametrize(("payload", "media"), [(OGG, "audio/ogg"), (WEBM, "audio/webm")])
def test_voice_journal_encrypts_and_only_plays_for_owner(
    sign_in: Callable[..., str], payload: bytes, media: str
) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(81)))
    stranger = bearer(sign_in(make_phone(82)))
    therapist = bearer(sign_in(make_phone(83), role="therapist"))
    reply = app.post(AP, {"audio": SimpleUploadedFile("random.txt", payload)}, **owner)
    assert reply.status_code == 201
    entry_id = reply.json()["id"]
    assert reply.json()["audio_format"] == media
    entry = JournalEntry.objects.get(pk=entry_id)
    assert entry.audio_ct is not None
    assert bytes(entry.audio_ct) != payload
    assert "body" not in app.get("/api/me/journal", **owner).json()["items"][0]
    path = f"/api/me/journal/{entry_id}/audio"
    opened = app.get(path, **owner)
    assert opened.content == payload and opened["Content-Type"] == media
    assert opened["Cache-Control"] == "no-store" and opened["Content-Disposition"] == "attachment"
    assert app.get(path, **stranger).status_code == 404
    assert app.get(path, **therapist).status_code == 403
    assert AccessLog.objects.filter(purpose=Purpose.JOURNAL).count() == 2
    assert app.delete(f"/api/me/journal/{entry_id}", **owner).status_code == 204
    assert app.get(path, **owner).status_code == 404


def test_voice_journal_rejects_unknown_and_oversized_media(sign_in: Callable[..., str]) -> None:
    owner = bearer(sign_in(make_phone(84)))
    app = Client()
    for payload in (b"<script>", OGG + b"0" * (2 * 1024 * 1024)):
        rejected = app.post(
            AP, {"audio": SimpleUploadedFile("clip.ogg", payload, "audio/ogg")}, **owner
        )
        assert rejected.status_code == 422
        assert rejected.json() == {"detail": "bad_audio"}
    assert not JournalEntry.objects.exists()


def test_voice_upload_saves_an_optional_owner_scoped_category(
    sign_in: Callable[..., str],
) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(89)))
    other = bearer(sign_in(make_phone(90)))
    bad = app.post(
        AP, {"audio": SimpleUploadedFile("memo.ogg", OGG), "category": "invalid"}, **owner
    )
    assert bad.status_code == 422 and not JournalEntry.objects.exists()
    saved = app.post(
        AP, {"audio": SimpleUploadedFile("memo.ogg", OGG), "category": "sleep"}, **owner
    )
    assert saved.status_code == 201 and saved["Cache-Control"] == "no-store"
    identity = saved.json()["id"]
    row = JournalEntry.objects.get(pk=identity)
    assert row.category_ct is not None and b"sleep" not in bytes(row.category_ct)
    assert row.category_index is not None and row.category_index != "sleep"
    detail = f"/api/me/journal/{identity}"
    assert app.get(detail, **owner).json()["category"] == "sleep"
    assert app.get(detail, **other).status_code == 404
    browse = "/api/me/journal/browse"
    for who, category, expected in (
        (owner, "sleep", [identity]),
        (owner, "work", []),
        (other, "sleep", []),
    ):
        response = app.post(browse, {"category": category}, "application/json", **who)
        assert [item["id"] for item in response.json()["items"]] == expected


def test_account_deletion_removes_voice_journal(sign_in: Callable[..., str]) -> None:
    app, owner = Client(), bearer(sign_in(make_phone(85)))
    created = app.post(AP, {"audio": SimpleUploadedFile("memo.ogg", OGG)}, **owner)
    assert created.status_code == 201
    assert app.delete("/api/me", **owner).status_code == 204
    assert not JournalEntry.objects.filter(pk=created.json()["id"]).exists()


def test_voice_uploads_can_be_disabled_without_removing_playback(
    sign_in: Callable[..., str],
) -> None:
    app, owner = Client(), bearer(sign_in(make_phone(86)))
    assert app.get(AP, **owner).json() == {"enabled": True}
    saved = app.post(AP, {"audio": SimpleUploadedFile("memo.ogg", OGG)}, **owner)
    assert saved.status_code == 201
    with override_settings(PRELAUNCH=False, VOICE_JOURNAL_UPLOADS=False):
        assert app.get(AP, **owner).json() == {"enabled": False}
        blocked = app.post(AP, {"audio": SimpleUploadedFile("memo.ogg", OGG)}, **owner)
        assert blocked.status_code == 403
        path = f"/api/me/journal/{saved.json()['id']}/audio"
        assert app.get(path, **owner).content == OGG
    assert JournalEntry.objects.count() == 1


@override_settings(PRELAUNCH=True, VOICE_JOURNAL_UPLOADS=False)
def test_prelaunch_audio_preview_advertises_no_upload(sign_in: Callable[..., str]) -> None:
    owner = bearer(sign_in(make_phone(581)))
    app = Client()
    response = app.get(AP, **owner)
    assert response["Cache-Control"] == "no-store"
    assert response.json() == {"enabled": False, "preview": True}
    blocked = app.post(AP, {"audio": SimpleUploadedFile("memo.ogg", OGG)}, **owner)
    assert blocked.status_code == 403
    assert not JournalEntry.objects.exists()


def test_owner_can_write_private_text_on_existing_voice_entry(sign_in: Callable[..., str]) -> None:
    app = Client()
    owner = bearer(sign_in(make_phone(87)))
    other = bearer(sign_in(make_phone(88)))
    summary = "متن خصوصی ساختگی کنار صدا"
    voice = app.post(AP, {"audio": SimpleUploadedFile("memo.ogg", OGG)}, **owner)
    voice_path = f"/api/me/journal/{voice.json()['id']}"
    plain = app.post("/api/me/journal", {"body": "نمونه"}, "application/json", **owner)
    plain_path = f"/api/me/journal/{plain.json()['id']}"
    companion = f"{voice_path}/audio-text"
    with override_settings(VOICE_JOURNAL_UPLOADS=False):
        assert app.put(companion, {"body": summary}, "application/json", **other).status_code == 404
        saved = app.put(companion, {"body": summary}, "application/json", **owner)
        assert saved.status_code == 204 and saved["Cache-Control"] == "no-store"
    assert (
        app.put(
            f"{plain_path}/audio-text", {"body": summary}, "application/json", **owner
        ).status_code
        == 404
    )
    stored = JournalEntry.objects.get(pk=voice.json()["id"])
    assert summary.encode() not in bytes(stored.body_ct)
    assert app.get(voice_path, **owner).json()["body"] == summary
    assert app.get(f"{voice_path}/audio", **owner).content == OGG
    assert app.put(companion, {"body": ""}, "application/json", **owner).status_code == 204
    assert app.get(voice_path, **owner).json()["body"] == ""
