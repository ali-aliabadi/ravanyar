from collections.abc import Callable
from datetime import timedelta
from io import StringIO
from uuid import UUID

import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from core.access import REFERRAL_VERSION
from core.crypto import blind_index
from core.models import (
    AccessLog,
    Account,
    Purpose,
    Referral,
    ReferralStatus,
    Review,
    TherapistProfile,
)
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/referrals"
JSON = "application/json"
SUMMARY = "خلاصهٔ ساختگی برای آزمون ارجاع"


def referral_parties(
    sign_in: Callable[..., str], base: int
) -> tuple[str, str, str, str, dict[str, str]]:
    therapist, client, booking = session(sign_in, base, timedelta(hours=-2))
    phone = make_phone(base + 2)
    recipient = sign_in(phone, role="therapist")
    specialist = Account.objects.get(phone_index=blind_index(phone))
    TherapistProfile.objects.create(
        account=specialist, display_name="متخصص نمونه", status=Review.APPROVED
    )
    note = f"/api/bookings/{booking}/note"
    assert post(f"{note}/manual", therapist, {"summary": SUMMARY}).status_code == 204
    payload = {"booking_id": booking, "recipient_id": str(specialist.pk)}
    return therapist, client, recipient, note, payload


def test_client_approves_only_the_fixed_snapshot_for_one_specialist(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, note, payload = referral_parties(sign_in, 580)
    stranger = sign_in(make_phone(583))
    assert post(PATH, recipient, payload).status_code == 404
    proposed = post(PATH, sender, payload)
    assert proposed.status_code == 201
    identity = proposed.json()["id"]
    endpoint = f"{PATH}/{identity}"
    receipt = f"{endpoint}/consent"
    snapshot = Referral.objects.get(pk=identity).snapshot_ct
    assert snapshot is not None and SUMMARY.encode() not in bytes(snapshot)
    assert get(PATH, recipient).json()["items"] == []
    assert get(endpoint, recipient).status_code == 404
    assert get(endpoint, stranger).status_code == 404
    assert get(endpoint, sender).json()["summary"] is None
    preview = get(endpoint, owner)
    assert preview["Cache-Control"] == "no-store"
    assert preview.json()["summary"] == SUMMARY and preview.json()["recipient"] == "متخصص نمونه"
    assert post(PATH, sender, payload).status_code == 409
    app = Client()
    assert app.put(note, {"summary": "ویرایش بعدی"}, JSON, **bearer(sender)).status_code == 204
    assert app.put(receipt, {"version": "old"}, JSON, **bearer(owner)).status_code == 422
    grant = {"version": REFERRAL_VERSION}
    assert app.put(receipt, grant, JSON, **bearer(stranger)).status_code == 404
    assert app.put(receipt, grant, JSON, **bearer(owner)).status_code == 204
    assert get(PATH, recipient).json()["count"] == 1
    assert "summary" not in get(PATH, recipient).json()["items"][0]
    opened = get(endpoint, recipient)
    assert opened["Cache-Control"] == "no-store"
    assert opened.json()["summary"] == SUMMARY
    assert "client" not in opened.json() and "transcript" not in opened.json()
    assert AccessLog.objects.filter(purpose=Purpose.REFERRAL, actor__role="therapist").exists()
    assert app.delete(receipt, **bearer(owner)).status_code == 204
    assert get(endpoint, recipient).status_code == 404
    closed = Referral.objects.get(pk=identity)
    assert closed.status == ReferralStatus.CLOSED and closed.snapshot_ct is None
    assert closed.version == REFERRAL_VERSION and closed.closed_at is not None


def test_approval_revocation_expiry_and_account_deletion(sign_in: Callable[..., str]) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 584)
    identity = post(PATH, sender, payload).json()["id"]
    endpoint = f"{PATH}/{identity}"
    app = Client()
    assert (
        app.put(
            f"{endpoint}/consent", {"version": REFERRAL_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    specialist = TherapistProfile.objects.filter(pk=UUID(payload["recipient_id"]))
    specialist.update(status=Review.REJECTED)
    assert get(endpoint, recipient).status_code == 404
    specialist.update(status=Review.APPROVED)
    Referral.objects.filter(pk=identity).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert get(endpoint, recipient).status_code == 404
    call_command("expire_notes", stdout=StringIO())
    assert Referral.objects.get(pk=identity).snapshot_ct is None
    assert post(PATH, sender, payload).status_code == 201
    assert app.delete("/api/me", **bearer(recipient)).status_code == 204
    assert not Referral.objects.exists()
