from collections.abc import Callable
from datetime import date, timedelta
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from core import notes
from core.access import REFERRAL_VERSION
from core.models import AccessLog, Purpose, Referral
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session
from core.tests.test_referrals_integration import referral_parties

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/record/timeline"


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
