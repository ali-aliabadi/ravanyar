from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Workshop, WorkshopRegistration, WorkshopUsefulnessReceipt
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, LIST, OWN, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_workshop_usefulness_closes_and_releases_only_a_coarse_band(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 1860)
    other, _ = published(sign_in, 1861)
    voters = [sign_in(make_phone(number)) for number in range(1870, 1883)]
    outsider = sign_in(make_phone(1883))
    learner_path = f"{LIST}/{identity}/usefulness"
    report_path = f"{OWN}/{identity}/usefulness"
    Workshop.objects.filter(pk=identity).update(capacity=len(voters))
    for voter in voters:
        assert post(f"{LIST}/{identity}/registration", voter, ACKNOWLEDGEMENT).status_code == 204
    assert get(learner_path, voters[0]).status_code == 404
    now = timezone.now()
    Workshop.objects.filter(pk=identity).update(
        start_at=now - timedelta(hours=2), end_at=now - timedelta(hours=1)
    )
    WorkshopRegistration.objects.filter(workshop_id=identity).update(attended_at=now)
    current = get(learner_path, voters[0])
    assert current["Cache-Control"] == "no-store"
    version = current.json()["version"]
    assert current.json() == {"version": version, "open": True, "submitted": False}
    assert get(learner_path, outsider).status_code == 404
    assert get(learner_path, organizer).status_code == 403
    assert get(report_path, other).status_code == 404
    assert get(report_path, voters[0]).status_code == 403
    assert get(report_path, organizer).json() == {"band": "collecting"}

    assert post(learner_path, voters[0], {"version": "old", "helpful": True}).status_code == 422
    for voter in voters[:8]:
        assert post(learner_path, voter, {"version": version, "helpful": True}).status_code == 204
    with monkeypatch.context() as future:
        future.setattr(timezone, "now", lambda: now + timedelta(days=8))
        assert get(report_path, organizer).json() == {"band": "suppressed"}
    for voter in voters[8:]:
        assert post(learner_path, voter, {"version": version, "helpful": False}).status_code == 204
    assert post(learner_path, voters[0], {"version": version, "helpful": False}).status_code == 204
    assert get(learner_path, voters[0]).json()["submitted"] is True
    assert get(report_path, organizer).json() == {"band": "collecting"}

    Workshop.objects.filter(pk=identity).update(
        start_at=now - timedelta(days=9), end_at=now - timedelta(days=8)
    )
    assert get(learner_path, voters[0]).json()["open"] is False
    assert post(learner_path, voters[0], {"version": version, "helpful": True}).status_code == 409
    report = get(report_path, organizer)
    assert report["Cache-Control"] == "no-store"
    assert report.json() == {"band": "mostly_helpful"}
    assert get(f"{LIST}/{identity}/feedback", voters[0]).json() == {"score": None}

    receipts = WorkshopUsefulnessReceipt.objects.filter(workshop_id=identity)
    assert receipts.count() == len(voters)
    assert Client().delete("/api/me", **bearer(voters[0])).status_code == 204
    assert receipts.count() == len(voters) - 1
    assert get(report_path, organizer).json() == {"band": "mostly_helpful"}

    assert Client().delete(f"{OWN}/{identity}/publish", **bearer(organizer)).status_code == 204
    assert get(report_path, organizer).status_code == 404
    assert get(learner_path, voters[1]).status_code == 404
    assert Workshop.objects.get(pk=identity).usefulness_tally_ct is None
    assert not receipts.exists()
