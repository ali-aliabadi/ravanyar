from collections.abc import Callable
from datetime import datetime, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Workshop
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, LIST, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
REMINDER = "/api/me/workshop-reminder"


def test_workshop_reminder_only_returns_the_next_eligible_start(
    sign_in: Callable[..., str],
) -> None:
    organizer, next_id = published(sign_in, 1840)
    _, later_id = published(sign_in, 1841)
    _, withdrawn_id = published(sign_in, 1842)
    _, started_id = published(sign_in, 1843)
    learner = sign_in(make_phone(1844))
    other = sign_in(make_phone(1845))
    for identity in (next_id, later_id, withdrawn_id, started_id):
        assert post(f"{LIST}/{identity}/registration", learner, ACKNOWLEDGEMENT).status_code == 204

    now = timezone.now().replace(microsecond=0)
    for identity, offset in ((next_id, 20), (later_id, 50), (withdrawn_id, 5), (started_id, -5)):
        start = now + timedelta(minutes=offset)
        Workshop.objects.filter(pk=identity).update(
            start_at=start, end_at=start + timedelta(hours=1)
        )
    Workshop.objects.filter(pk=withdrawn_id).update(published_at=None)

    app = Client()
    first = get(REMINDER, learner)
    assert first["Cache-Control"] == "no-store"
    assert set(first.json()) == {"starts_at"}
    assert datetime.fromisoformat(first.json()["starts_at"]) == now + timedelta(minutes=20)
    assert get(REMINDER, other).json() == {"starts_at": None}
    assert get(REMINDER, organizer).status_code == 403
    assert app.get(REMINDER).status_code == 401
    assert app.delete(f"{LIST}/{next_id}/registration", **bearer(learner)).status_code == 204
    after_cancel = get(REMINDER, learner).json()
    assert datetime.fromisoformat(after_cancel["starts_at"]) == now + timedelta(minutes=50)
