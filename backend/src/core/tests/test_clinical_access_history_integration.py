from collections.abc import Callable

import pytest

from core.crypto import blind_index
from core.models import AccessLog, Account, Decision, Purpose, Review, TherapistProfile
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/record/access-history"


def test_history_only_reveals_successful_therapist_reads_of_the_owners_record(
    sign_in: Callable[..., str],
) -> None:
    first_phone, therapist_phone, other_phone = [make_phone(number) for number in (570, 571, 572)]
    client = sign_in(first_phone)
    clinician = sign_in(therapist_phone, role="therapist")
    other = sign_in(other_phone)
    owner, therapist, other_client = [
        Account.objects.get(phone_index=blind_index(phone))
        for phone in (first_phone, therapist_phone, other_phone)
    ]
    profile = TherapistProfile.objects.create(
        account=therapist, display_name="درمانگر نمونه", status=Review.APPROVED
    )
    for purpose in (Purpose.SESSION_NOTE, Purpose.EXERCISE, Purpose.JOURNAL_SHARE):
        AccessLog.objects.create(
            actor=therapist, subject=owner, purpose=purpose, decision=Decision.ALLOWED
        )
    for actor, subject, purpose, decision in (
        (owner, owner, Purpose.JOURNAL, Decision.ALLOWED),
        (therapist, owner, Purpose.SESSION_NOTE, Decision.DENIED),
        (therapist, owner, Purpose.BOOKING, Decision.ALLOWED),
        (therapist, other_client, Purpose.EXERCISE, Decision.ALLOWED),
    ):
        AccessLog.objects.create(actor=actor, subject=subject, purpose=purpose, decision=decision)
    response = get(PATH, client)
    assert response["Cache-Control"] == "no-store"
    items = response.json()["items"]
    assert [row["purpose"] for row in items] == ["journal_share", "exercise", "session_note"]
    assert all(row["therapist"] == "درمانگر نمونه" for row in items)
    assert all(set(row) == {"therapist", "purpose", "at"} for row in items)
    assert get(PATH, other).json()["count"] == 1
    assert get(PATH, clinician).status_code == 403

    profile.status = Review.REJECTED
    profile.save(update_fields=["status"])
    assert all(row["therapist"] == "" for row in get(PATH, client).json()["items"])
