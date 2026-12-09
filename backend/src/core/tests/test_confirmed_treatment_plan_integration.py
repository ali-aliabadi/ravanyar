from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import pytest
from django.test import Client

from core.access import REFERRAL_VERSION
from core.crypto import blind_index
from core.models import AccessLog, Account, Purpose, Review, SessionNote, TherapistProfile
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"


def test_confirmed_treatment_plan_remains_with_the_care_pair(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking = session(sign_in, 1750, timedelta(hours=-2))
    specialist_phone = make_phone(1752)
    specialist = sign_in(specialist_phone, role="therapist")
    recipient = Account.objects.get(phone_index=blind_index(specialist_phone))
    TherapistProfile.objects.create(
        account=recipient, display_name="متخصص ساختگی", status=Review.APPROVED
    )
    outsider = sign_in(make_phone(1753))
    note = f"/api/bookings/{booking}/note"
    plan = "برنامهٔ ساختگی برای بازبینی"
    body = {"summary": "خلاصهٔ ساختگی", "treatment_plan": plan, "follow_up": "پیگیری نمونه"}
    assert post(f"{note}/manual", client, body).status_code == 403
    assert (
        post(f"{note}/manual", therapist, body | {"treatment_plan": "x" * 2401}).status_code == 422
    )
    assert post(f"{note}/manual", therapist, body).status_code == 204
    row = SessionNote.objects.get(pk=UUID(booking))
    assert row.treatment_plan_ct is not None and plan.encode() not in bytes(row.treatment_plan_ct)
    result = get(note, client)
    assert result["Cache-Control"] == "no-store"
    assert result.json()["treatment_plan"] == get(note, therapist).json()["treatment_plan"] == plan
    assert AccessLog.objects.filter(actor=row.booking.client, purpose=Purpose.SESSION_NOTE).exists()
    assert get(note, specialist).status_code == get(note, outsider).status_code == 404
    assert AccessLog.objects.filter(actor=recipient, purpose=Purpose.SESSION_NOTE).count() == 0

    app = Client()
    assert (
        app.put(note, {"summary": "ویرایش آزمایشی"}, JSON, **bearer(therapist)).status_code == 204
    )
    assert get(note, client).json()["treatment_plan"] == plan
    assert row.changes.count() == 1
    response = post(
        "/api/me/referrals", therapist, {"booking_id": booking, "recipient_id": str(recipient.pk)}
    )
    referral = f"/api/me/referrals/{response.json()['id']}"
    assert (
        app.put(
            f"{referral}/consent", {"version": REFERRAL_VERSION}, JSON, **bearer(client)
        ).status_code
        == 204
    )
    shared = get(referral, specialist)
    assert shared.json()["summary"] == "ویرایش آزمایشی"
    assert "treatment_plan" not in shared.json() and plan.encode() not in shared.content

    changed = body | {"treatment_plan": ""}
    assert app.put(note, changed, JSON, **bearer(therapist)).status_code == 204
    assert "treatment_plan" not in get(note, client).json()
    row.refresh_from_db()
    assert row.treatment_plan_ct is None and row.changes.count() == 2
