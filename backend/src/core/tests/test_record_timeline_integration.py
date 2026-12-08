from collections.abc import Callable
from datetime import date, timedelta
from uuid import UUID

import pytest
from django.test import Client

from core import notes
from core.models import AccessLog, Purpose
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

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
