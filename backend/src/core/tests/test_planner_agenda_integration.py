from collections.abc import Callable
from datetime import datetime, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import (
    AccessLog,
    Account,
    Booking,
    BookingStatus,
    MentorRequest,
    Purpose,
    Slot,
    Workshop,
)
from core.planner_dates import at_tehran_time, tehran_today
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post, session
from core.tests.test_workshop_registration_integration import ACKNOWLEDGEMENT, published

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_agenda_uses_tehran_boundaries_and_existing_permissions(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, finished_id = session(sign_in, 560, timedelta(hours=-2))
    other = sign_in(make_phone(562))
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    start = today + timedelta(days=1)
    assignment = f"/api/therapist/exercises/{finished_id}"
    inside = post(assignment, therapist, {"text": "تمرین آزمایشی", "due_on": start.isoformat()})
    assert inside.status_code == 201
    assert post(assignment, therapist, {"text": "تمرین بدون مهلت"}).status_code == 201
    outside = post(assignment, therapist, {"text": "تمرین قبلی", "due_on": today.isoformat()})
    assert outside.status_code == 201
    booking = Booking.objects.get(pk=finished_id)
    week_start = timezone.localtime(timezone.now(), ZoneInfo("Asia/Tehran")).replace(
        year=start.year, month=start.month, day=start.day, hour=0, minute=0, second=0, microsecond=0
    )
    for offset, status in (
        (timedelta(minutes=-1), BookingStatus.BOOKED),
        (timedelta(), BookingStatus.BOOKED),
        (timedelta(hours=1), BookingStatus.CANCELLED),
        (timedelta(hours=2), BookingStatus.MOVED),
        (timedelta(days=7), BookingStatus.BOOKED),
    ):
        slot = Slot.objects.create(
            therapist_id=booking.slot.therapist_id, start_at=week_start + offset
        )
        Booking.objects.create(client_id=booking.client_id, slot=slot, status=status)

    app = Client()
    path = "/api/me/planner/agenda"
    query = {"week": start.isoformat()}
    result = app.get(path, query, **bearer(client))
    assert result.status_code == 200 and result["Cache-Control"] == "no-store"
    assert len(result.json()["appointments"]) == 1
    assert datetime.fromisoformat(result.json()["appointments"][0]["start_at"]) == week_start
    assert result.json()["exercises"] == [
        {
            "id": inside.json()["id"],
            "due_on": start.isoformat(),
            "complete": False,
            "label": "تمرین آزمایشی",
        }
    ]
    assert AccessLog.objects.filter(purpose=Purpose.EXERCISE, actor_id=booking.client_id).exists()
    assert app.get(path, query, **bearer(other)).json() == {"appointments": [], "exercises": []}
    assert app.get(path, query, **bearer(therapist)).status_code == 403
    assert app.get(path, {"week": "9999-12-31"}, **bearer(client)).status_code == 422


def test_recent_overdue_exercises_are_private_and_exclude_completed_assignments(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking_id = session(sign_in, 566, timedelta(days=-10))
    other = sign_in(make_phone(568))
    today = tehran_today()
    assignment = f"/api/therapist/exercises/{booking_id}"
    created_at = at_tehran_time(today - timedelta(days=8), time.min)
    with patch.object(timezone, "now", return_value=created_at):
        ids = {}
        for offset in (-8, -7, -1, 0):
            result = post(
                assignment,
                therapist,
                {"text": "تمرین ساختگی", "due_on": (today + timedelta(days=offset)).isoformat()},
            )
            assert result.status_code == 201
            ids[offset] = result.json()["id"]
        undated = post(assignment, therapist, {"text": "بدون مهلت"})
        assert undated.status_code == 201

    app = Client()
    path = "/api/me/planner/exercises/overdue"
    response = app.get(path, **bearer(client))
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert [row["id"] for row in response.json()] == [ids[-7], ids[-1]]
    assert app.get(path, **bearer(other)).json() == []
    assert app.get(path, **bearer(therapist)).status_code == 403
    assert app.get(path).status_code == 401
    completion = app.put(
        f"/api/me/exercises/{ids[-1]}", {"complete": True}, "application/json", **bearer(client)
    )
    assert completion.status_code == 204
    assert [row["id"] for row in app.get(path, **bearer(client)).json()] == [ids[-7]]


def test_today_exercise_reminder_uses_the_tehran_date_and_requires_opt_in(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    today = tehran_today()
    now = at_tehran_time(today, time(0, 15))
    monkeypatch.setattr(timezone, "now", lambda: now)
    therapist, client, booking_id = session(sign_in, 570, timedelta(hours=-2))
    other = sign_in(make_phone(572))
    assignment = f"/api/therapist/exercises/{booking_id}"
    due = post(assignment, therapist, {"text": "تمرین ساختگی", "due_on": today.isoformat()})
    later = post(
        assignment, therapist, {"text": "فردا", "due_on": (today + timedelta(days=1)).isoformat()}
    )
    assert due.status_code == later.status_code == 201
    assert post(assignment, therapist, {"text": "بدون مهلت"}).status_code == 201
    identity = due.json()["id"]
    path = "/api/me/planner/exercises/today"
    reminder = "/api/me/planner/today-reminder"
    opt_in = f"{reminder}?include_exercises=true"
    response = get(path, client)
    assert response["Cache-Control"] == "no-store"
    assert response.json() == [
        {"id": identity, "due_on": today.isoformat(), "complete": False, "label": "تمرین ساختگی"}
    ]
    assert get(reminder, client).json() == {"due": False}
    state = get(opt_in, client)
    assert state["Cache-Control"] == "no-store"
    assert state.json() == {"due": True}
    assert get(path, other).json() == []
    assert get(opt_in, other).json() == {"due": False}
    assert get(path, therapist).status_code == get(opt_in, therapist).status_code == 403
    completion = Client().put(
        f"/api/me/exercises/{identity}", {"complete": True}, "application/json", **bearer(client)
    )
    assert completion.status_code == 204
    assert get(path, client).json()[0]["complete"] is True
    assert get(opt_in, client).json() == {"due": False}
    now += timedelta(days=1)
    assert get(opt_in, client).json() == {"due": True}
    assert get(path, client).json()[0]["id"] == later.json()["id"]


def test_agenda_only_includes_owned_confirmed_academic_sessions(
    sign_in: Callable[..., str],
) -> None:
    mentor, learner, booking_id = session(sign_in, 785, timedelta(hours=-2))
    other_phone = make_phone(787)
    other = sign_in(other_phone)
    other_account = Account.objects.get(phone_index=blind_index(other_phone))
    booking = Booking.objects.get(pk=booking_id)
    week = timezone.localdate(timezone=ZoneInfo("Asia/Tehran")) + timedelta(days=1)
    start = datetime(week.year, week.month, week.day, 0, 30, tzinfo=ZoneInfo("Asia/Tehran"))
    current = MentorRequest.objects.create(
        learner_id=booking.client_id,
        mentor_id=booking.slot.therapist_id,
        topic="case_study",
        status="accepted",
        proposed_start=start,
    )
    MentorRequest.objects.create(
        learner=other_account,
        mentor_id=booking.slot.therapist_id,
        topic="case_study",
        status="accepted",
        proposed_start=start + timedelta(hours=2),
        confirmed_at=timezone.now(),
    )
    app = Client()
    path = "/api/me/planner/agenda"
    query = {"week": week.isoformat()}
    calendar = f"{path}/{week.isoformat()}/learning-calendar"
    assert "academic_sessions" not in app.get(path, query, **bearer(learner)).json()
    assert app.get(calendar, **bearer(learner)).status_code == 409

    current.confirmed_at = timezone.now()
    current.save(update_fields=["confirmed_at"])
    result = app.get(path, query, **bearer(learner))
    assert result["Cache-Control"] == "no-store"
    (entry,) = result.json()["academic_sessions"]
    assert set(entry) == {"start_at"} and datetime.fromisoformat(entry["start_at"]) == start
    download = app.get(calendar, {"minutes_before": 15}, **bearer(learner))
    assert download.status_code == 200 and download["Cache-Control"] == "no-store"
    assert download["Content-Disposition"] == 'attachment; filename="learning-week.ics"'
    content = download.content.decode()
    assert content.count("BEGIN:VEVENT") == 1 and "SUMMARY:Learning reminder" in content
    assert "TRIGGER:-PT15M" in content and str(current.pk) not in content
    assert str(other_account.pk) not in content and "case_study" not in content
    (other_entry,) = app.get(path, query, **bearer(other)).json()["academic_sessions"]
    assert datetime.fromisoformat(other_entry["start_at"]) == start + timedelta(hours=2)
    assert app.get(path, query, **bearer(mentor)).status_code == 403
    future = {"week": (week + timedelta(days=7)).isoformat()}
    assert "academic_sessions" not in app.get(path, future, **bearer(learner)).json()
    assert (
        app.delete(f"/api/me/mentoring-requests/{current.pk}", **bearer(learner)).status_code == 204
    )
    assert "academic_sessions" not in app.get(path, query, **bearer(learner)).json()
    assert app.get(calendar, **bearer(learner)).status_code == 409


def test_agenda_only_includes_owned_active_workshop_reservations(
    sign_in: Callable[..., str],
) -> None:
    organizer, identity = published(sign_in, 796)
    attendee, other = (sign_in(make_phone(number)) for number in (797, 798))
    start = Workshop.objects.get(pk=identity).start_at
    week = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    path = "/api/me/planner/agenda"
    seat = f"/api/workshops/{identity}/registration"
    app = Client()
    query = {"week": week.isoformat()}
    assert "workshops" not in app.get(path, query, **bearer(attendee)).json()
    assert post(seat, attendee, ACKNOWLEDGEMENT).status_code == 204
    joined = app.get(path, query, **bearer(attendee))
    assert joined["Cache-Control"] == "no-store"
    (event,) = joined.json()["workshops"]
    assert set(event) == {"start_at"}
    assert abs(datetime.fromisoformat(event["start_at"]) - start) < timedelta(milliseconds=1)
    assert "workshops" not in app.get(path, query, **bearer(other)).json()
    assert (
        "workshops"
        not in app.get(
            path, {"week": (week + timedelta(days=7)).isoformat()}, **bearer(attendee)
        ).json()
    )
    assert app.delete(seat, **bearer(attendee)).status_code == 204
    assert "workshops" not in app.get(path, query, **bearer(attendee)).json()
    assert post(seat, attendee, ACKNOWLEDGEMENT).status_code == 204
    assert (
        app.delete(f"/api/therapist/workshops/{identity}/publish", **bearer(organizer)).status_code
        == 204
    )
    assert "workshops" not in app.get(path, query, **bearer(attendee)).json()


def test_agenda_returns_only_distinct_active_goal_review_days(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, booking = session(sign_in, 905, timedelta(hours=-2))
    other = sign_in(make_phone(907))
    today = timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))
    week = today + timedelta(days=1)
    date = (week + timedelta(days=2)).isoformat()
    goals = f"/api/therapist/care-goals/{booking}"
    payload = {"text": "برنامهٔ بالینی ساختگی", "review_on": date}
    first = post(goals, therapist, payload).json()["id"]
    second = post(goals, therapist, payload).json()["id"]
    assert (
        post(
            goals, therapist, payload | {"review_on": (week + timedelta(days=7)).isoformat()}
        ).status_code
        == 201
    )
    query = {"week": week.isoformat()}
    path = "/api/me/planner/agenda"
    app = Client()
    response = app.get(path, query, **bearer(client))
    assert response["Cache-Control"] == "no-store"
    assert response.json() == {"appointments": [], "exercises": [], "goal_reviews": [date]}
    assert "goal_reviews" not in app.get(path, query, **bearer(other)).json()

    assert (
        app.put(
            f"/api/therapist/care-goals/{first}/status",
            {"state": "closed"},
            "application/json",
            **bearer(therapist),
        ).status_code
        == 204
    )
    assert app.get(path, query, **bearer(client)).json()["goal_reviews"] == [date]
    assert (
        app.put(
            f"/api/therapist/care-goals/{second}/status",
            {"state": "active", "review_on": None},
            "application/json",
            **bearer(therapist),
        ).status_code
        == 204
    )
    assert "goal_reviews" not in app.get(path, query, **bearer(client)).json()
    assert AccessLog.objects.filter(purpose=Purpose.CARE_GOAL, actor__role="client").exists()


def test_workshop_stages_cross_the_week_boundary_without_exposing_other_attendees(
    sign_in: Callable[..., str],
) -> None:
    organizer, identity = published(sign_in, 981)
    attendee, other = (sign_in(make_phone(number)) for number in (982, 983))
    tz = ZoneInfo("Asia/Tehran")
    week = timezone.localdate(timezone=tz) + timedelta(days=2)
    start = datetime(week.year, week.month, week.day, tzinfo=tz)
    Workshop.objects.filter(pk=identity).update(
        start_at=start - timedelta(minutes=10), end_at=start + timedelta(minutes=40)
    )
    app = Client()
    agenda = f"/api/therapist/workshops/{identity}/agenda"
    payload = {
        "stages": [
            {"kind": "welcome", "minutes_after_start": 0},
            {"kind": "practice", "minutes_after_start": 10},
            {"kind": "wrap", "minutes_after_start": 30},
        ]
    }
    assert app.put(agenda, payload, "application/json", **bearer(organizer)).status_code == 204
    seat = f"/api/workshops/{identity}/registration"
    assert post(seat, attendee, ACKNOWLEDGEMENT).status_code == 204
    path = "/api/me/planner/agenda"
    query = {"week": week.isoformat()}
    response = app.get(path, query, **bearer(attendee))
    assert response["Cache-Control"] == "no-store"
    assert "workshops" not in response.json()
    practice, wrap = response.json()["workshop_stages"]
    assert set(practice) == {"kind", "start_at"}
    assert practice["kind"] == "practice" and datetime.fromisoformat(practice["start_at"]) == start
    assert wrap["kind"] == "wrap"
    calendar = f"{path}/{week.isoformat()}/learning-calendar"
    download = app.get(calendar, **bearer(attendee))
    assert download.status_code == 200 and download.content.count(b"BEGIN:VEVENT") == 2
    assert b"practice" not in download.content and b"wrap" not in download.content
    assert app.get(calendar, **bearer(other)).status_code == 409
    assert "workshop_stages" not in app.get(path, query, **bearer(other)).json()
    assert app.delete(seat, **bearer(attendee)).status_code == 204
    assert "workshop_stages" not in app.get(path, query, **bearer(attendee)).json()
    assert app.get(calendar, **bearer(attendee)).status_code == 409
