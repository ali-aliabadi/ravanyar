from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import pytest
from django.utils import timezone

from core import notes
from core.models import Booking, NoteStatus, Review, SessionNote, Slot, TherapistProfile
from core.tests.conftest import make_phone
from core.tests.test_call_integration import get, post, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
MANUAL = "/api/therapist/notes/manual"
SUMMARY = "خلاصهٔ ساختگی برای آزمون ثبت دستی"


def test_therapist_can_publish_manually_after_call_closes(sign_in: Callable[..., str]) -> None:
    therapist, client, booking_id = session(sign_in, 982, timedelta(minutes=-59))
    path = f"/api/bookings/{booking_id}/note"
    payload = {"summary": SUMMARY}
    assert get(MANUAL, therapist).json() == []
    assert post(f"{path}/manual", therapist, payload).status_code == 409
    booking = Booking.objects.get(pk=booking_id)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now() - timedelta(hours=2))
    foreign = sign_in(make_phone(984), role="therapist")
    eligible = get(MANUAL, therapist)
    assert eligible["Cache-Control"] == "no-store"
    assert [item["booking_id"] for item in eligible.json()] == [booking_id]
    assert get(MANUAL, foreign).json() == []
    assert get(MANUAL, client).status_code == 403
    assert post(f"{path}/manual", foreign, payload).status_code == 404
    assert post(f"{path}/manual", client, payload).status_code == 403
    assert post(f"{path}/manual", therapist, {"summary": "  "}).status_code == 422
    assert post(f"{path}/manual", therapist, payload).status_code == 204
    assert post(f"{path}/manual", therapist, {"summary": "متن جایگزین"}).status_code == 409
    record = SessionNote.objects.get(pk=UUID(booking_id))
    assert record.summary_ct is not None
    assert SUMMARY.encode() not in bytes(record.summary_ct)
    assert record.status == NoteStatus.CONFIRMED and record.transcript_ct == []
    assert get(path, client).json() == {"status": "confirmed", "summary": SUMMARY, "transcript": ""}
    assert get("/api/me/bookings", client).json()[0]["summary"] is True
    assert get(MANUAL, therapist).json() == []


def test_manual_summary_respects_existing_draft_and_approval(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 985, timedelta(hours=-2))
    path = f"/api/bookings/{booking_id}/note"
    identity = UUID(booking_id)
    notes.start(identity)
    notes.draft(identity, "پیش‌نویس ساختگی")
    assert get(MANUAL, therapist).json() == []
    assert post(f"{path}/manual", therapist, {"summary": SUMMARY}).status_code == 409
    assert get(path, client).status_code == 404
    SessionNote.objects.filter(pk=identity).update(status=NoteStatus.DISCARDED, summary_ct=None)
    TherapistProfile.objects.update(status=Review.REJECTED)
    assert post(f"{path}/manual", therapist, {"summary": SUMMARY}).status_code == 404
    TherapistProfile.objects.update(status=Review.APPROVED)
    assert post(f"{path}/manual", therapist, {"summary": SUMMARY}).status_code == 204
    assert get(path, client).json()["summary"] == SUMMARY
