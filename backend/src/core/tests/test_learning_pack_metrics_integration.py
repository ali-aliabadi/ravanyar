from collections.abc import Callable
from datetime import date, time, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core import appointment_metrics
from core.access import seal
from core.crypto import aad, blind_index
from core.models import Account, LearningPackPurchase, PackPurchaseStatus
from core.planner_dates import at_tehran_time
from core.tests.conftest import make_phone
from core.tests.test_appointment_metrics_integration import clients
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/admin/product-metrics"


@pytest.fixture
def admin(sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch) -> str:
    phone = make_phone(7410)
    token = sign_in(phone)
    Account.objects.filter(phone_index=blind_index(phone)).update(role="admin")
    monkeypatch.setattr(appointment_metrics, "tehran_today", lambda: date(2026, 12, 3))
    return token


def attempt(
    owner: Account,
    created: date = date(2026, 11, 5),
    *,
    granted: date | None = None,
    completed: date | None = None,
    demo: bool = False,
) -> None:
    row = LearningPackPurchase(
        client=owner,
        offer_index=blind_index("synthetic-learning-metrics"),
        expires_at=timezone.now() + timedelta(minutes=10),
        status=PackPurchaseStatus.GRANTED if granted else PackPurchaseStatus.PENDING,
        demo=demo,
        verified_at=at_tehran_time(granted, time.min) if granted else None,
        access_until=at_tehran_time(granted + timedelta(days=1), time.min) if granted else None,
        completed_at=at_tehran_time(completed, time.min) if completed else None,
    )
    row.offer_ct = seal(owner, aad("core_learningpackpurchase", "offer", row.pk), b"{}")
    row.save()
    LearningPackPurchase.objects.filter(pk=row.pk).update(
        created_at=at_tehran_time(created, time.min)
    )


def test_learning_metrics_suppress_small_client_samples(
    sign_in: Callable[..., str], admin: str
) -> None:
    member = sign_in(make_phone(7411))
    assert get(PATH, member).status_code == 403
    subjects = clients(sign_in, 5)
    for subject in subjects[:4]:
        for _ in range(3):
            attempt(subject)
    attempt(subjects[4], granted=date(2026, 11, 5), demo=True)
    assert get(PATH, admin).json()["learning"] == {
        "attempts": None,
        "granted_percent": None,
        "completed_percent": None,
    }
    attempt(subjects[4], granted=date(2026, 11, 5))
    assert get(PATH, admin).json()["learning"] == {
        "attempts": 13,
        "granted_percent": None,
        "completed_percent": None,
    }


def test_learning_metrics_share_the_report_period_and_avoid_encrypted_payloads(
    sign_in: Callable[..., str], admin: str
) -> None:
    subjects = clients(sign_in, 16)
    for subject in subjects[:5]:
        attempt(subject, date(2026, 11, 1), granted=date(2026, 11, 6), completed=date(2026, 11, 20))
    for subject in subjects[5:10]:
        attempt(
            subject, date(2026, 11, 30), granted=date(2026, 11, 30), completed=date(2026, 12, 1)
        )
    for subject in subjects[10:15]:
        attempt(subject, date(2026, 11, 30), granted=date(2026, 12, 1))
    attempt(subjects[0], date(2026, 10, 31))
    attempt(subjects[1], date(2026, 12, 1))
    attempt(subjects[15])
    Account.objects.filter(pk=subjects[15].pk).update(is_active=False)
    with CaptureQueriesContext(connection) as queries:
        response = get(PATH, admin)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    data = response.json()
    assert data["appointments"]["first_day"] == "2026-11-01"
    assert data["appointments"]["last_day"] == "2026-11-30"
    assert data["learning"] == {"attempts": 15, "granted_percent": 67, "completed_percent": 50}
    purchase_queries = (
        entry["sql"]
        for entry in queries.captured_queries
        if "core_learningpackpurchase" in entry["sql"]
    )
    for query in purchase_queries:
        assert all(field not in query for field in ("offer_ct", "authority_ct", "reference_ct"))
