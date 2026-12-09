from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core import referrals
from core.access import SECOND_OPINION_VERSION
from core.crypto import blind_index
from core.models import Account, Referral, ReferralStatus, Review, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_referrals_integration import JSON, PATH, SUMMARY, referral_parties

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


@pytest.mark.parametrize("cleanup_first", [False, True])
def test_sender_can_offer_a_fresh_alternative_after_unanswered_expiry(
    sign_in: Callable[..., str], cleanup_first: bool
) -> None:
    sender, client, prior_recipient, _, payload = referral_parties(sign_in, 1701)
    phone = make_phone(1704)
    replacement = sign_in(phone, role="therapist")
    specialist = Account.objects.get(phone_index=blind_index(phone))
    TherapistProfile.objects.create(
        account=specialist, display_name="متخصص نمونه", status=Review.APPROVED
    )
    original = post(PATH, sender, payload | {"consultation_question": "پرسش ساختگی"}).json()["id"]
    prior = f"{PATH}/{original}"
    alternative = f"{prior}/alternative"
    choice = {"recipient_id": str(specialist.pk)}
    app = Client()
    assert (
        app.put(
            f"{prior}/consent", {"version": SECOND_OPINION_VERSION}, JSON, **bearer(client)
        ).status_code
        == 204
    )
    assert post(alternative, sender, choice).status_code == 409
    Referral.objects.filter(pk=original).update(expires_at=timezone.now() - timedelta(seconds=1))
    if cleanup_first:
        assert referrals.expire() == 1
        original_row = Referral.objects.get(pk=original)
        assert original_row.status == ReferralStatus.CLOSED
        assert original_row.unanswered_expired_at == original_row.expires_at
        assert original_row.snapshot_ct is None and original_row.question_ct is None
    previous = get(prior, sender).json()
    assert previous["status"] == "closed" and previous["unanswered_expiry"] is True
    assert previous["alternative_excluded_recipient"] == payload["recipient_id"]
    assert get(prior, prior_recipient).status_code == 404
    assert get(prior, client).json()["unanswered_expiry"] is False
    assert post(alternative, sender, {"recipient_id": payload["recipient_id"]}).status_code == 409
    created = post(alternative, sender, choice)
    assert created.status_code == 201
    new_referral = f"{PATH}/{created.json()['id']}"
    assert get(new_referral, replacement).status_code == 404
    preview = get(new_referral, client).json()
    assert preview["status"] == "proposed" and preview["summary"] == SUMMARY
    assert preview["consultation_question"] is None


@pytest.mark.parametrize("closing_event", ["accepted", "withdrawn", "unshared"])
def test_other_closed_referrals_do_not_become_unanswered_alternatives(
    sign_in: Callable[..., str], closing_event: str
) -> None:
    sender, client, recipient, _, payload = referral_parties(sign_in, 1706)
    original = post(PATH, sender, payload | {"consultation_question": "پرسش ساختگی"}).json()["id"]
    prior = f"{PATH}/{original}"
    app = Client()
    if closing_event != "unshared":
        assert (
            app.put(
                f"{prior}/consent", {"version": SECOND_OPINION_VERSION}, JSON, **bearer(client)
            ).status_code
            == 204
        )
    if closing_event == "accepted":
        assert (
            app.put(
                f"{prior}/response", {"decision": "accept"}, JSON, **bearer(recipient)
            ).status_code
            == 204
        )
    if closing_event == "withdrawn":
        assert app.delete(f"{prior}/consent", **bearer(client)).status_code == 204
    Referral.objects.filter(pk=original).update(expires_at=timezone.now() - timedelta(seconds=1))
    referrals.expire()
    detail = get(prior, sender).json()
    assert detail["unanswered_expiry"] is False
    assert detail["alternative_excluded_recipient"] is None
