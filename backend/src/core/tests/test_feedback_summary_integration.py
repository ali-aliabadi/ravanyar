from collections.abc import Callable
from datetime import timedelta

import pytest
from django.conf import settings
from django.test import Client
from django.utils import timezone

from core.access import SESSION_FEEDBACK_SHARE_VERSION
from core.models import Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_feedback_preview_rechecks_distinct_current_synthetic_shares(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = therapist(sign_in, 1290)
    phones = [make_phone(number) for number in range(1291, 1296)]
    people = [sign_in(phone) for phone in phones]
    http = Client()
    summary = "/api/therapist/shared-feedback/experience-summary"
    assert get(summary, provider).status_code == 403
    monkeypatch.setattr(settings, "PRELAUNCH", True)
    monkeypatch.setattr(settings, "TEST_PHONES", frozenset([make_phone(1290), *phones]))
    assert get("/api/me", provider).json()["demo_feedback_summary"] is True
    assert get(summary, people[0]).status_code == 403

    def shared(client: str, score: int, days_ago: int) -> str:
        now = timezone.now()
        slot = post(
            "/api/therapist/slots", provider, {"start_at": (now + timedelta(days=2)).isoformat()}
        ).json()["id"]
        identity = post("/api/bookings", client, {"slot_id": slot}).json()["id"]
        Slot.objects.filter(pk=slot).update(start_at=now - timedelta(days=days_ago))
        path = f"/api/me/bookings/{identity}/feedback"
        assert (
            http.put(path, {"score": score}, "application/json", **bearer(client)).status_code
            == 204
        )
        share = f"{path}/share"
        decision = {
            "version": SESSION_FEEDBACK_SHARE_VERSION,
            "revision": get(share, client).json()["revision"],
        }
        assert http.put(share, decision, "application/json", **bearer(client)).status_code == 204
        return share

    for score, client in enumerate(people[:4], 1):
        shared(client, score, days_ago=3)
    shared(people[0], 5, days_ago=2)
    shared(people[4], 1, days_ago=91)
    assert get(summary, provider).json() is None
    last = shared(people[4], 5, days_ago=2)
    report = get(summary, provider)
    assert report.status_code == 200 and report["Cache-Control"] == "no-store"
    assert report.json() == {"contributors": 5, "mean": "3.8"}
    assert http.delete(last, **bearer(people[4])).status_code == 204
    assert get(summary, provider).json() is None
