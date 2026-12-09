from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import (
    JOURNAL_SHARE_VERSION,
    OPINION_SHARE_VERSION,
    REFERRAL_VERSION,
    SECOND_OPINION_VERSION,
    WRITTEN_OPINION_VERSION,
)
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


def test_record_lists_separate_grants_to_the_correct_therapists(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, _, proposal = referral_parties(sign_in, 1740)
    record = "/api/me/record/sharing"
    identity = post(PATH, sender, proposal | {"consultation_question": "پرسش ساختگی"}).json()["id"]
    path = f"{PATH}/{identity}"
    opinion = f"{path}/written-opinion"
    goals = f"{path}/goals"
    rating = f"/api/me/bookings/{proposal['booking_id']}/feedback"
    app = Client()

    def update(target: str, payload: dict[str, str | int], actor: str = owner) -> None:
        assert app.put(target, payload, JSON, **bearer(actor)).status_code == 204

    update(f"{path}/consent", {"version": SECOND_OPINION_VERSION})
    update(f"{path}/response", {"decision": "accept"}, recipient)
    update(f"{opinion}/consent", {"version": WRITTEN_OPINION_VERSION})
    opinion_text = "نظر دوم ساختگی و خصوصی"
    assert post(opinion, recipient, {"text": opinion_text}).status_code == 204
    goal_text = "هدف ساختگی و خصوصی"
    update("/api/me/record/profile", {"goals": goal_text, "background": "", "medications": ""})
    update(rating, {"score": 5})
    assert [item["kind"] for item in get(record, owner).json()["items"]] == ["referral"]

    approval = ("version", "revision")
    update(goals, {field: get(goals, owner).json()[field] for field in approval})
    update(f"{opinion}/share", {"version": OPINION_SHARE_VERSION})
    rating_share = f"{rating}/share"
    update(rating_share, {field: get(rating_share, owner).json()[field] for field in approval})
    listed = get(record, owner)
    shares = {item["kind"]: item for item in listed.json()["items"]}
    assert set(shares) == {"referral", "referral_goals", "written_opinion", "session_rating"}
    assert shares["referral_goals"]["recipient"] == shares["referral"]["recipient"]
    assert shares["referral_goals"]["expires_at"] == shares["referral"]["expires_at"]
    assert shares["written_opinion"]["recipient"] == shares["session_rating"]["recipient"]
    assert shares["written_opinion"]["recipient"] != shares["referral"]["recipient"]
    assert shares["session_rating"]["id"] == proposal["booking_id"]
    assert opinion_text.encode() not in listed.content and goal_text.encode() not in listed.content

    assert app.delete(goals, **bearer(owner)).status_code == 204
    update(rating, {"score": 4})
    remaining = {item["kind"] for item in get(record, owner).json()["items"]}
    assert remaining == {"referral", "written_opinion"}
    assert app.delete(f"{opinion}/share", **bearer(owner)).status_code == 204
    assert [item["kind"] for item in get(record, owner).json()["items"]] == ["referral"]
