from collections.abc import Callable
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from core.access import JOURNAL_SHARE_VERSION
from core.models import AccessLog, JournalEntry, JournalShare, Purpose, Review, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session
from core.tests.test_journal_audio_integration import OGG

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JOURNAL = "/api/me/journal"
RECEIVED = "/api/therapist/journal-shares"
TEXT = "متن ساختگی برای آزمون اشتراک دفترچه"


def test_edits_require_private_current_text_and_fresh_sharing(sign_in: Callable[..., str]) -> None:
    therapist, owner, booking = session(sign_in, 1795, timedelta(hours=-2))
    other = sign_in(make_phone(1797))
    entry = post(JOURNAL, owner, {"body": TEXT, "category": "work"}).json()
    path = f"{JOURNAL}/{entry['id']}"
    sharing = f"{path}/share"
    request = {"booking_id": booking, "version": JOURNAL_SHARE_VERSION}
    first_share = post(sharing, owner, request).json()["id"]
    correction = "نسخهٔ اصلاح‌شده و ساختگی برای آزمون"
    changes = {"body": correction, "revision": None}
    app = Client()
    assert app.put(f"{path}/text", changes, "application/json", **bearer(other)).status_code == 404
    assert app.put(f"{path}/text", changes, "application/json", **bearer(owner)).status_code == 409
    assert get(f"{RECEIVED}/{first_share}", therapist).json()["body"] == TEXT
    assert app.delete(f"{sharing}/{first_share}", **bearer(owner)).status_code == 204
    saved = app.put(f"{path}/text", changes, "application/json", **bearer(owner))
    assert saved.status_code == 204 and saved["Cache-Control"] == "no-store"
    revised = get(path, owner).json()
    assert revised["body"] == correction and revised["revision"]
    assert revised["created_at"] == entry["created_at"] and revised["category"] == "work"
    assert correction.encode() not in bytes(JournalEntry.objects.get(pk=entry["id"]).body_ct)
    assert app.put(f"{path}/text", changes, "application/json", **bearer(owner)).status_code == 409
    assert post(sharing, owner, request).status_code == 409
    assert get(RECEIVED, therapist).json()["count"] == 0
    next_share = post(sharing, owner, request | {"revision": revised["revision"]}).json()["id"]
    assert next_share != first_share
    assert get(f"{RECEIVED}/{next_share}", therapist).json()["body"] == correction
    assert get(f"{RECEIVED}/{first_share}", therapist).status_code == 404


def test_share_one_text_entry_then_withdraw(sign_in: Callable[..., str]) -> None:
    therapist, owner, booking = session(sign_in, 480, timedelta(hours=-2))
    other_therapist = sign_in(make_phone(482), role="therapist")
    other_client = sign_in(make_phone(483))
    entry = post(JOURNAL, owner, {"body": TEXT}).json()["id"]
    path = f"{JOURNAL}/{entry}/share"
    state = get(path, owner)
    assert state["Cache-Control"] == "no-store"
    assert state.json()["version"] == JOURNAL_SHARE_VERSION
    assert state.json()["active"] is None
    assert [row["booking_id"] for row in state.json()["choices"]] == [booking]
    request = {"booking_id": booking, "version": JOURNAL_SHARE_VERSION}
    assert get(path, other_client).status_code == 404
    assert post(path, other_client, request).status_code == 404
    assert post(path, owner, request | {"version": "old"}).status_code == 422
    issued = post(path, owner, request)
    assert issued.status_code == 201
    share_id = issued.json()["id"]
    assert post(path, owner, request).json()["id"] == share_id
    assert get(path, owner).json()["active"]["id"] == share_id

    read_path = f"{RECEIVED}/{share_id}"
    assert "body" not in get(RECEIVED, therapist).json()["items"][0]
    assert get(RECEIVED, other_therapist).json()["items"] == []
    assert get(read_path, other_therapist).status_code == 404
    assert get(read_path, other_client).status_code == 403
    response = get(read_path, therapist)
    assert response["Cache-Control"] == "no-store" and response.json() == {"body": TEXT}
    assert AccessLog.objects.filter(purpose=Purpose.JOURNAL_SHARE, decision="allowed").count() == 1
    assert Client().delete(f"{path}/{share_id}", **bearer(other_client)).status_code == 404
    assert Client().delete(f"{path}/{share_id}", **bearer(owner)).status_code == 204
    assert JournalShare.objects.get(pk=share_id).withdrawn_at is not None
    assert get(read_path, therapist).status_code == 404
    assert get(RECEIVED, therapist).json()["items"] == []
    assert get(f"{JOURNAL}/{entry}", owner).json()["body"] == TEXT
    second = post(path, owner, request).json()["id"]
    assert second != share_id
    assert Client().delete(f"{path}/{share_id}", **bearer(owner)).status_code == 204
    assert get(f"{RECEIVED}/{second}", therapist).status_code == 200
    assert Client().delete(f"{JOURNAL}/{entry}", **bearer(owner)).status_code == 204
    assert not JournalShare.objects.exists()


def test_audio_and_unapproved_therapists_cannot_use_shares(sign_in: Callable[..., str]) -> None:
    therapist, owner, booking = session(sign_in, 485, timedelta(hours=-2))
    audio = Client().post(
        f"{JOURNAL}/audio", {"audio": SimpleUploadedFile("test.ogg", OGG)}, **bearer(owner)
    )
    assert audio.status_code == 201
    voice_path = f"{JOURNAL}/{audio.json()['id']}/share"
    request = {"booking_id": booking, "version": JOURNAL_SHARE_VERSION}
    assert get(voice_path, owner).status_code == 404
    assert post(voice_path, owner, request).status_code == 404
    assert (
        Client()
        .put(
            f"{JOURNAL}/{audio.json()['id']}/text",
            {"body": TEXT, "revision": None},
            "application/json",
            **bearer(owner),
        )
        .status_code
        == 404
    )
    entry = post(JOURNAL, owner, {"body": TEXT}).json()["id"]
    path = f"{JOURNAL}/{entry}/share"
    share_id = post(path, owner, request).json()["id"]
    read_path = f"{RECEIVED}/{share_id}"
    TherapistProfile.objects.update(status=Review.REJECTED)
    assert get(read_path, therapist).status_code == 404
    assert post(path, owner, request).status_code == 404
    assert Client().delete("/api/me", **bearer(therapist)).status_code == 204
    assert not JournalShare.objects.exists()
    assert get(f"{JOURNAL}/{entry}", owner).json()["body"] == TEXT


def test_time_limited_grant_expires_without_removing_journal_entry(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, owner, booking = session(sign_in, 1280, timedelta(hours=-2))
    entry = post(JOURNAL, owner, {"body": TEXT}).json()["id"]
    path = f"{JOURNAL}/{entry}/share"
    record = "/api/me/record/sharing"
    request = {"booking_id": booking, "version": JOURNAL_SHARE_VERSION, "duration_days": 7}
    for invalid in (True, 0, 31, "7"):
        assert post(path, owner, request | {"duration_days": invalid}).status_code == 422
    issued = post(path, owner, request)
    assert issued.status_code == 201
    share_id = issued.json()["id"]
    saved = JournalShare.objects.get(pk=share_id)
    assert saved.expires_at == saved.given_at + timedelta(days=7)
    assert post(path, owner, request).json()["id"] == share_id
    assert post(path, owner, request | {"duration_days": 30}).status_code == 409
    issued_until = get(path, owner).json()["active"]["expires_at"]
    assert get(RECEIVED, therapist).json()["items"][0]["expires_at"] == issued_until
    assert get(record, owner).json()["items"][0]["expires_at"] == issued_until
    assert get(f"{RECEIVED}/{share_id}", therapist).status_code == 200

    assert saved.expires_at is not None
    expires_at = saved.expires_at
    monkeypatch.setattr(timezone, "now", lambda: expires_at)
    assert get(f"{RECEIVED}/{share_id}", therapist).status_code == 404
    assert get(RECEIVED, therapist).json()["items"] == []
    assert get(path, owner).json()["active"] is None
    assert get(record, owner).json()["items"] == []
    entry_path = f"{JOURNAL}/{entry}"
    assert get(entry_path, owner).json()["body"] == TEXT
    assert (
        Client()
        .put(
            f"{entry_path}/text",
            {"body": f"{TEXT}!", "revision": None},
            "application/json",
            **bearer(owner),
        )
        .status_code
        == 204
    )
    revision = get(entry_path, owner).json()["revision"]
    renewed = post(path, owner, request | {"revision": revision}).json()["id"]
    assert renewed != share_id
    assert get(f"{RECEIVED}/{renewed}", therapist).json()["body"] == f"{TEXT}!"
    saved.refresh_from_db()
    assert saved.withdrawn_at == expires_at
