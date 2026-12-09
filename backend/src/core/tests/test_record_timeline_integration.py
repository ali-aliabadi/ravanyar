from collections.abc import Callable
from datetime import date, time, timedelta
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from core import notes
from core.access import REFERRAL_VERSION
from core.models import AccessLog, Exercise, Purpose, Referral, SessionNote, SessionNoteChange
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session
from core.tests.test_referrals_integration import referral_parties

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/record/timeline"


def test_note_saves_preserve_the_confirmation_and_add_private_update_events(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, identity = session(sign_in, 941, timedelta(hours=-3))
    outsider = sign_in(make_phone(943))
    note = f"/api/bookings/{identity}/note"
    initial = timezone.now().replace(microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: initial)
    assert post(f"{note}/manual", therapist, {"summary": "یادداشت نمونه اولیه"}).status_code == 204
    confirmation = get(f"{PATH}?kind=session_note", client).json()["items"][0]
    assert confirmation["entry_id"] == identity
    app = Client()
    for hours in (1, 2):
        changed = initial + timedelta(hours=hours)
        monkeypatch.setattr(timezone, "now", lambda changed=changed: changed)
        assert (
            app.put(
                note,
                {"summary": f"یادداشت ساختگی {hours}"},
                "application/json",
                **bearer(therapist),
            ).status_code
            == 204
        )

    response = get(PATH, client)
    first, second, original = response.json()["items"]
    assert response["Cache-Control"] == "no-store" and response.json()["count"] == 3
    assert original == confirmation
    assert first["kind"] == second["kind"] == "session_note_update"
    assert first["at"] > second["at"] > original["at"]
    assert first["booking_id"] == second["booking_id"] == identity
    assert "یادداشت ساختگی" not in response.content.decode()
    filtered = get(f"{PATH}?kind=session_note_update", client).json()
    assert filtered == {"items": [first, second], "count": 2}
    assert get(PATH, outsider).json() == {"items": [], "count": 0}
    assert get(note, client).json()["summary"] == "یادداشت ساختگی 2"
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not SessionNoteChange.objects.filter(note_id=UUID(identity)).exists()


def test_timeline_dates_use_tehran_midnight_and_each_event_time(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    therapist, client, identity = session(sign_in, 1890, timedelta(hours=-3))
    outsider = sign_in(make_phone(1892))
    now = timezone.now()
    monkeypatch.setattr(timezone, "now", lambda: now)
    start = at_tehran_time(tehran_today() - timedelta(days=6), time.min)
    earlier = start - timedelta(microseconds=1)
    api = Client()
    note = f"/api/bookings/{identity}/note"
    assert post(f"{note}/manual", therapist, {"summary": "یادداشت نمونه"}).status_code == 204
    SessionNote.objects.filter(pk=UUID(identity)).update(confirmed_at=earlier)
    assert (
        api.put(
            note, {"summary": "اصلاح ساختگی"}, "application/json", **bearer(therapist)
        ).status_code
        == 204
    )
    for instant in (earlier, start):
        exercise = post(f"/api/therapist/exercises/{identity}", therapist, {"text": "تمرین ساختگی"})
        Exercise.objects.filter(pk=exercise.json()["id"]).update(created_at=instant)

    recent = get(f"{PATH}?days=7", client)
    assert recent["Cache-Control"] == "no-store"
    assert [item["kind"] for item in recent.json()["items"]] == ["session_note_update", "exercise"]
    assert get(f"{PATH}?days=7&kind=exercise", client).json()["count"] == 1
    assert get(f"{PATH}?days=30&kind=exercise", client).json()["count"] == 2
    assert get(f"{PATH}?days=90&kind=session_note", client).json()["count"] == 1
    assert get(f"{PATH}?days=7", outsider).json() == {"items": [], "count": 0}
    assert get(f"{PATH}?days=8", client).status_code == 422


def test_care_timeline_lists_owned_metadata_and_pages_across_entry_types(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 931, timedelta(hours=-3))
    outsider = sign_in(make_phone(933))
    note = f"/api/bookings/{identity}/note"
    text = "محتوای درمانی ساختگی برای آزمون"
    notes.start(UUID(identity))
    notes.draft(UUID(identity), text)
    assert get(PATH, client).json()["count"] == 0
    app = Client()
    headers = bearer(therapist)
    assert app.put(note, {"summary": text}, "application/json", **headers).status_code == 204
    assessment = {
        "instrument": "نمونه",
        "assessed_on": date(2025, 1, 15).isoformat(),
        "result": text,
    }
    assert (
        app.put(
            f"/api/therapist/assessments/{identity}", assessment, "application/json", **headers
        ).status_code
        == 204
    )
    assert (
        post(f"/api/therapist/care-goals/{identity}", therapist, {"text": text}).status_code == 201
    )
    for _ in range(20):
        assert (
            post(f"/api/therapist/exercises/{identity}", therapist, {"text": text}).status_code
            == 201
        )
    recent = get(PATH, client)
    older = get(f"{PATH}?page=2", client)
    assert recent["Cache-Control"] == "no-store"
    assert recent.json()["count"] == older.json()["count"] == 23
    filtered = get(f"{PATH}?kind=assessment", client)
    assert filtered.json()["count"] == 1
    assert filtered.json()["items"][0]["kind"] == "assessment"
    assert get(f"{PATH}?kind=exercise", client).json()["count"] == 20
    assert get(f"{PATH}?kind=referral_ended", client).json() == {"items": [], "count": 0}
    assert get(f"{PATH}?kind=unknown", client).status_code == 422
    assert len(recent.json()["items"]) == 20
    tail = older.json()["items"]
    assert [row["kind"] for row in tail] == ["goal", "assessment", "session_note"]
    assert all(row["booking_id"] == identity for row in tail)
    assert [row["at"] for row in tail] == sorted((row["at"] for row in tail), reverse=True)
    assert text not in recent.content.decode() + older.content.decode()
    assert get(PATH, outsider).json()["items"] == []
    assert get(PATH, therapist).status_code == 403
    assert AccessLog.objects.filter(purpose=Purpose.RECORD_TIMELINE).exists()
    assert app.delete("/api/me", **headers).status_code == 204
    assert get(PATH, client).json()["items"] == []


def test_timeline_referral_uses_consent_dates_and_effective_expiry(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 934)
    created = post("/api/me/referrals", sender, payload)
    assert created.status_code == 201
    identity = created.json()["id"]
    assert get(PATH, owner).json()["items"][0]["kind"] == "session_note"
    consent = f"/api/me/referrals/{identity}/consent"
    app = Client()
    assert (
        app.put(
            consent, {"version": REFERRAL_VERSION, "days": 2}, "application/json", **bearer(owner)
        ).status_code
        == 204
    )
    (opened, _) = get(PATH, owner).json()["items"]
    assert opened["kind"] == "referral_shared" and opened["entry_id"] == identity
    saved = Referral.objects.get(pk=identity)
    assert saved.closed_at is None
    monkeypatch.setattr(timezone, "now", lambda: saved.expires_at)
    (ended, previous, _) = get(PATH, owner).json()["items"]
    assert ended["kind"] == "referral_ended" and ended["entry_id"] == identity
    assert ended["at"] > previous["at"]
    assert get(PATH, recipient).status_code == 403
    assert get(PATH, sign_in(make_phone(937))).json()["items"] == []
    assert Referral.objects.get(pk=identity).closed_at is None
