from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import JOURNAL_SHARE_VERSION, REFERRAL_VERSION
from core.models import Referral
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_referrals_integration import JSON, PATH, referral_parties

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_client_can_see_current_referral_and_journal_permissions_without_content(
    sign_in: Callable[..., str],
) -> None:
    therapist, owner, recipient, _, proposal = referral_parties(sign_in, 1720)
    other_client = sign_in(make_phone(1723))
    record = "/api/me/record/sharing"
    journal_text = "متن ساختگی خصوصی برای آزمون"
    entry = post("/api/me/journal", owner, {"body": journal_text}).json()["id"]
    journal = f"/api/me/journal/{entry}/share"
    shared_entry = post(
        journal, owner, {"booking_id": proposal["booking_id"], "version": JOURNAL_SHARE_VERSION}
    ).json()["id"]
    ref = post(PATH, therapist, proposal).json()["id"]
    app = Client()
    assert get(record, owner).json()["count"] == 1
    consent = f"{PATH}/{ref}/consent"
    assert app.put(consent, {"version": REFERRAL_VERSION}, JSON, **bearer(owner)).status_code == 204

    response = get(record, owner)
    assert response["Cache-Control"] == "no-store"
    assert journal_text.encode() not in response.content
    assert response.json()["count"] == 2
    current = {item["kind"]: item for item in response.json()["items"]}
    assert set(current["journal"]) == {
        "id",
        "kind",
        "resource_id",
        "given_at",
        "recipient",
        "expires_at",
    }
    assert current["journal"]["id"] == shared_entry
    assert current["journal"]["resource_id"] == entry
    assert current["journal"]["expires_at"] is None
    assert current["referral"]["id"] == ref
    assert current["referral"]["expires_at"] is not None
    assert get(record, therapist).status_code == get(record, recipient).status_code == 403
    assert get(record, other_client).json() == {"count": 0, "items": []}

    address = f"{journal}/{shared_entry}"
    assert app.delete(address, **bearer(other_client)).status_code == 404
    assert app.delete(address, **bearer(owner)).status_code == 204
    assert get(f"/api/therapist/journal-shares/{shared_entry}", therapist).status_code == 404
    assert get(f"/api/me/journal/{entry}", owner).json()["body"] == journal_text
    assert [item["kind"] for item in get(record, owner).json()["items"]] == ["referral"]
    Referral.objects.filter(pk=ref).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert get(record, owner).json() == {"count": 0, "items": []}
