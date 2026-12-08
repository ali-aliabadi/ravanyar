from collections.abc import Callable

import pytest
from django.test import Client
from django.utils import timezone

from core import zarinpal
from core.access import seal
from core.crypto import aad, blind_index
from core.models import AccessLog, Account, Checkout, CheckoutStatus, Purpose
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.tests.test_checkout_integration import PRICE, accounts

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
QUEUE = "/api/admin/payment-reviews"


def test_live_payment_reference_is_audited_and_available_only_during_review(
    sign_in: Callable[..., str],
) -> None:
    therapist, owner_token, other, slot, _ = accounts(sign_in)
    owner = Account.objects.get(phone_index=blind_index(make_phone(972)))
    admin_phone = make_phone(1150)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    staff = Account.objects.get(phone_index=blind_index(admin_phone))

    def fixture(mode: zarinpal.Mode) -> Checkout:
        case = Checkout.objects.create(
            client=owner,
            slot_id=slot,
            amount=PRICE,
            expires_at=timezone.now(),
            status=CheckoutStatus.REVIEW,
            gateway_mode=mode,
            verified_at=timezone.now(),
            gateway_account_index=blind_index("synthetic-merchant")
            if mode == zarinpal.Mode.LIVE
            else "",
        )
        case.reference_ct = seal(owner, aad("core_checkout", "reference", case.pk), b"1720")
        case.save(update_fields=["reference_ct"])
        return case

    live = fixture(zarinpal.Mode.LIVE)
    sandbox = fixture(zarinpal.Mode.SANDBOX)
    queue = {row["id"]: row for row in get(QUEUE, admin).json()["items"]}
    assert queue[str(live.pk)]["can_reconcile"] is True
    assert "reference" not in queue[str(live.pk)]
    assert "can_reconcile" not in queue[str(sandbox.pk)]
    path = f"{QUEUE}/{live.pk}/reference"
    for actor in (therapist, owner_token, other):
        assert get(path, actor).status_code == 403
    assert Client().get(path).status_code == 401
    assert get(f"{QUEUE}/{sandbox.pk}/reference", admin).status_code == 404
    details = get(path, admin)
    assert details.status_code == 200 and details["Cache-Control"] == "no-store"
    assert details.json() == {
        "id": str(live.pk),
        "amount": PRICE,
        "verified_at": queue[str(live.pk)]["verified_at"],
        "reference": "1720",
    }
    assert (
        AccessLog.objects.filter(
            actor=staff, subject=owner, purpose=Purpose.PAYMENT_RECONCILIATION, decision="allowed"
        ).count()
        == 1
    )
    assert post(f"{QUEUE}/{live.pk}", admin).status_code == 204
    assert get(path, admin).status_code == 404

    remaining = fixture(zarinpal.Mode.LIVE)
    assert Client().delete("/api/me", **bearer(owner_token)).status_code == 204
    assert get(f"{QUEUE}/{remaining.pk}/reference", admin).status_code == 404
