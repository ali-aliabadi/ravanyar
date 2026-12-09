from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import pytest
from django.test import Client
from django.utils import timezone

from core import notes
from core.models import Booking, NoteStatus, Review, SessionNote, Slot, TherapistProfile
from core.tests.conftest import bearer, make_phone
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


def test_confirmed_follow_up_is_private_and_an_older_editor_preserves_it(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 911, timedelta(hours=-2))
    other = sign_in(make_phone(913))
    path = f"/api/bookings/{identity}/note"
    focus = "مرور موضوع جلسه بعد در این داده ساختگی"
    app = Client()
    assert (
        post(f"{path}/manual", therapist, {"summary": SUMMARY, "follow_up": focus}).status_code
        == 204
    )
    response = get(path, client)
    assert response["Cache-Control"] == "no-store"
    assert response.json()["follow_up"] == focus
    assert get(path, therapist).json()["follow_up"] == focus
    assert get(path, other).status_code == 404
    stored = SessionNote.objects.get(pk=UUID(identity))
    assert stored.follow_up_ct is not None and focus.encode() not in bytes(stored.follow_up_ct)
    assert (
        app.put(
            path, {"summary": "خلاصهٔ به‌روز"}, "application/json", **bearer(therapist)
        ).status_code
        == 204
    )
    assert get(path, client).json()["follow_up"] == focus
    TherapistProfile.objects.filter(account_id=stored.booking.slot.therapist_id).update(
        status=Review.REJECTED
    )
    assert get(path, therapist).status_code == 404
    assert (
        app.put(path, {"summary": SUMMARY}, "application/json", **bearer(therapist)).status_code
        == 404
    )
    assert get(path, client).json()["follow_up"] == focus
    TherapistProfile.objects.filter(account_id=stored.booking.slot.therapist_id).update(
        status=Review.APPROVED
    )
    edited = app.put(
        path, {"summary": SUMMARY, "follow_up": ""}, "application/json", **bearer(therapist)
    )
    assert edited.status_code == 204 and "follow_up" not in get(path, client).json()
    stored.refresh_from_db()
    assert stored.follow_up_ct is None


def test_preparation_shows_follow_up_from_only_the_immediately_prior_session(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, previous = session(sign_in, 914, timedelta(hours=-4))
    other_client = sign_in(make_phone(916))
    other_therapist = sign_in(make_phone(917), role="therapist")
    now = timezone.now()

    def book(token: str, offset: timedelta) -> str:
        start = (now + timedelta(days=3) + offset).isoformat()
        slot = post("/api/therapist/slots", therapist, {"start_at": start}).json()["id"]
        identity: str = post("/api/bookings", token, {"slot_id": slot}).json()["id"]
        Slot.objects.filter(pk=slot).update(start_at=now + offset)
        return identity

    focus = "موضوع ساختگی جلسه پیش"
    assert (
        post(
            f"/api/bookings/{previous}/note/manual",
            therapist,
            {"summary": SUMMARY, "follow_up": focus},
        ).status_code
        == 204
    )
    foreign = book(other_client, timedelta(hours=-3))
    assert (
        post(
            f"/api/bookings/{foreign}/note/manual",
            therapist,
            {"summary": SUMMARY, "follow_up": "دیگری"},
        ).status_code
        == 204
    )
    assignment = {"text": "تمرین نمونهٔ خصوصی"}
    finished = f"/api/therapist/exercises/{previous}"
    assigned = post(finished, therapist, assignment)
    assert assigned.status_code == 201
    assert post(finished, therapist, assignment).status_code == 201
    assert post(f"/api/therapist/exercises/{foreign}", therapist, assignment).status_code == 201
    assert (
        Client()
        .put(
            f"/api/me/exercises/{assigned.json()['id']}",
            {"complete": True},
            "application/json",
            **bearer(client),
        )
        .status_code
        == 204
    )
    upcoming = book(client, timedelta(days=2))
    path = f"/api/therapist/bookings/{upcoming}/previous-follow-up"
    result = get(path, therapist)
    assert result.status_code == 200 and result["Cache-Control"] == "no-store"
    assert result.json()["text"] == focus and result.json()["start_at"]
    assert result.json()["exercise_progress"] == {"assigned": 2, "completed": 1}
    assert "تمرین نمونهٔ خصوصی" not in result.content.decode()
    assert get(path, client).status_code == 403
    assert get(path, other_therapist).status_code == 404
    recent = book(client, timedelta(hours=-2))
    assert get(path, therapist).json() == {"text": None, "start_at": None}
    assert post(f"/api/therapist/exercises/{recent}", therapist, assignment).status_code == 201
    assert get(path, therapist).json() == {
        "text": None,
        "start_at": None,
        "exercise_progress": {"assigned": 1, "completed": 0},
    }
    assert post(f"/api/bookings/{upcoming}/cancel", client).status_code == 200
    assert get(path, therapist).status_code == 409
