from collections.abc import Callable
from datetime import UTC, timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import AccessLog, Purpose, Workshop, WorkshopRegistration
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post
from core.workshop_registration import PARTICIPATION_VERSION

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
OWN = "/api/therapist/workshops"
LIST = "/api/workshops"
MY = "/api/me/workshop-registrations"
ACKNOWLEDGEMENT = {"version": PARTICIPATION_VERSION}


def test_fictional_case_filter_reuses_workshop_scope_and_registration(
    sign_in: Callable[..., str],
) -> None:
    organizer = therapist(sign_in, 956)
    other = therapist(sign_in, 957)
    learner = sign_in(make_phone(958))
    start = timezone.now() + timedelta(days=5)
    draft = {
        "title": "کارگاه نمونهٔ مطالعهٔ موردی",
        "description": "گفت‌وگو دربارهٔ روایت ساختگی",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 4,
    }
    ordinary = post(OWN, organizer, draft | {"title": "کارگاه عمومی نمونه"}).json()["id"]
    identity = post(OWN, organizer, draft).json()["id"]
    item = f"{OWN}/{identity}"
    choice = f"{item}/study-case"
    tagged = f"{LIST}?study_only=true"
    body = {"case": "new-job"}
    app = Client()
    assert app.put(choice, body, "application/json", **bearer(other)).status_code == 404
    assert app.put(choice, body, "application/json", **bearer(learner)).status_code == 403
    assert (
        app.put(
            choice, {"case": "private-file"}, "application/json", **bearer(organizer)
        ).status_code
        == 422
    )
    assert app.put(choice, body, "application/json", **bearer(organizer)).status_code == 204
    assert app.put(item, draft, "application/json", **bearer(organizer)).status_code == 204
    assert get(tagged, learner).json()["count"] == 0
    assert post(f"{OWN}/{ordinary}/publish", organizer).status_code == 204
    assert post(f"{item}/publish", organizer).status_code == 204
    assert (
        app.put(choice, {"case": None}, "application/json", **bearer(organizer)).status_code == 409
    )
    assert get(LIST, learner).json()["count"] == 2
    response = get(tagged, learner)
    assert response["Cache-Control"] == "no-store"
    assert response.json()["count"] == 1
    (visible,) = response.json()["items"]
    assert visible["id"] == identity and visible["study_case"] == "new-job"
    assert post(f"{LIST}/{identity}/registration", learner, ACKNOWLEDGEMENT).status_code == 204
    assert get(MY, learner).json()["items"][0]["workshop_id"] == identity
    assert app.delete(f"{item}/publish", **bearer(organizer)).status_code == 204
    assert (
        app.put(choice, {"case": None}, "application/json", **bearer(organizer)).status_code == 409
    )
    assert get(tagged, learner).json()["count"] == 0


def test_workshop_breakout_groups_preserve_private_seat_assignments(
    sign_in: Callable[..., str],
) -> None:
    organizer = therapist(sign_in, 791)
    clients = [sign_in(make_phone(number)) for number in (792, 793, 794, 795)]
    start = timezone.now() + timedelta(days=5)
    draft = {
        "title": "کارگاه نمونه",
        "description": "تمرین گروهی نمونه",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 4,
    }
    assert post(OWN, organizer, draft | {"group_size": 1}).status_code == 422
    assert post(OWN, organizer, draft | {"group_size": 5}).status_code == 422
    created = post(OWN, organizer, draft | {"group_size": 2})
    assert created.status_code == 201
    identity = created.json()["id"]
    assert post(f"{OWN}/{identity}/publish", organizer).status_code == 204
    path = f"{LIST}/{identity}/registration"
    for token in clients[:3]:
        assert post(path, token, ACKNOWLEDGEMENT).status_code == 204
        assert post(path, token, ACKNOWLEDGEMENT).status_code == 204
    assert [get(MY, token).json()["items"][0]["group_number"] for token in clients[:3]] == [1, 1, 2]
    assert get(MY, organizer).status_code == 403
    assert get(MY, clients[3]).json()["items"] == []
    assert "group_number" not in get(LIST, clients[3]).json()["items"][0]
    assert get(OWN, organizer).json()["items"][0]["group_size"] == 2
    assert Client().delete(path, **bearer(clients[0])).status_code == 204
    assert get(MY, clients[0]).json()["items"][0]["group_number"] is None
    assert post(path, clients[3], ACKNOWLEDGEMENT).status_code == 204
    assert get(MY, clients[3]).json()["items"][0]["group_number"] == 1
    assert get(MY, clients[2]).json()["items"][0]["group_number"] == 2


def test_breakout_exercise_is_sealed_and_limited_to_assigned_seats(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer = therapist(sign_in, 856)
    other_organizer = therapist(sign_in, 857)
    client, other = (sign_in(make_phone(number)) for number in (858, 859))
    start = timezone.now() + timedelta(days=2)
    draft = {
        "title": "کارگاه ساختگی",
        "description": "معرفی عمومی",
        "delivery": "online",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 4,
    }
    identity = post(OWN, organizer, draft | {"group_size": 2}).json()["id"]
    ordinary = post(OWN, organizer, draft).json()["id"]
    owner = f"{OWN}/{identity}/breakout-exercise"
    attendee = f"{LIST}/{identity}/breakout-exercise"
    register = f"{LIST}/{identity}/registration"
    brief = {"text": "در گروه خود یک گفت‌وگوی ساختگی تمرین کنید."}
    app = Client()

    def save(path: str, token: str, payload: dict[str, str]) -> int:
        return app.put(path, payload, "application/json", **bearer(token)).status_code

    assert save(f"{OWN}/{ordinary}/breakout-exercise", organizer, brief) == 409
    assert save(owner, other_organizer, brief) == 404
    assert get(attendee, client).status_code == 404
    assert save(owner, organizer, brief) == 204
    assert get(owner, organizer).json() == brief
    stored = Workshop.objects.get(pk=identity)
    assert stored.breakout_ct is not None
    assert brief["text"].encode() not in bytes(stored.breakout_ct)
    assert post(f"{OWN}/{identity}/publish", organizer).status_code == 204
    assert post(register, client, ACKNOWLEDGEMENT).status_code == 204
    response = get(attendee, client)
    assert response["Cache-Control"] == "no-store" and response.json() == brief
    assert get(attendee, other).status_code == 404
    assert brief["text"] not in get(LIST, client).content.decode()
    assert brief["text"] not in get(f"{LIST}/{identity}/calendar", client).content.decode()
    assert get(f"{LIST}/{identity}/instructions", client).json() == {"text": ""}
    assert AccessLog.objects.filter(purpose=Purpose.WORKSHOP_BREAKOUT).exists()
    assert app.delete(register, **bearer(client)).status_code == 204
    assert get(attendee, client).status_code == 404
    assert post(register, client, ACKNOWLEDGEMENT).status_code == 204
    assert save(owner, organizer, {"text": ""}) == 204
    assert get(attendee, client).json() == {"text": ""}
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(hours=1))
    assert get(attendee, client).status_code == 404
    assert save(owner, organizer, brief) == 409


def published(sign_in: Callable[..., str], number: int) -> tuple[str, str]:
    organizer = therapist(sign_in, number)
    start = timezone.now() + timedelta(days=5)
    created = post(
        OWN,
        organizer,
        {
            "title": "کارگاه نمونه",
            "description": "متن عمومی نمونه",
            "delivery": "online",
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=1)).isoformat(),
            "capacity": 1,
        },
    )
    assert created.status_code == 201
    identity = created.json()["id"]
    assert post(f"{OWN}/{identity}/publish", organizer).status_code == 204
    return organizer, identity


def test_workshop_calendar_is_private_and_requires_an_upcoming_registration(
    sign_in: Callable[..., str],
) -> None:
    organizer, identity = published(sign_in, 653)
    client = sign_in(make_phone(654))
    other = sign_in(make_phone(655))
    access = f"{LIST}/{identity}/calendar"
    register = f"{LIST}/{identity}/registration"
    assert get(access, organizer).status_code == 403
    assert get(access, client).status_code == 404
    assert post(register, client, ACKNOWLEDGEMENT).status_code == 204
    assert get(access, other).status_code == 404
    result = get(access, client)
    assert result.status_code == 200
    assert result["Cache-Control"] == "no-store"
    assert result["Content-Type"] == "text/calendar; charset=utf-8"
    assert result["Content-Disposition"] == 'attachment; filename="workshop.ics"'
    lines = result.content.decode().split("\r\n")
    workshop = Workshop.objects.get(pk=identity)
    assert f"DTSTART:{workshop.start_at.astimezone(UTC):%Y%m%dT%H%M%SZ}" in lines
    assert f"DTEND:{workshop.end_at.astimezone(UTC):%Y%m%dT%H%M%SZ}" in lines
    assert "SUMMARY:Workshop" in lines
    assert "CLASS:PRIVATE" in lines
    assert "TRIGGER:-PT30M" in lines
    at_start = get(f"{access}?minutes_before=0", client)
    assert "TRIGGER:PT0S" in at_start.content.decode()
    early = get(f"{access}?minutes_before=60", client)
    assert "TRIGGER:-PT60M" in early.content.decode()
    assert get(f"{access}?minutes_before=121", client).status_code == 422
    assert get(f"{access}?minutes_before=60", other).status_code == 404
    assert workshop.title not in result.content.decode()
    assert identity not in result.content.decode()
    app = Client()
    assert app.delete(register, **bearer(client)).status_code == 204
    assert get(access, client).status_code == 409
    assert post(register, client, ACKNOWLEDGEMENT).status_code == 204
    assert app.delete(f"{OWN}/{identity}/publish", **bearer(organizer)).status_code == 204
    assert get(access, client).status_code == 409


def test_workshop_seats_are_scoped_idempotent_and_available_after_cancellation(
    sign_in: Callable[..., str],
) -> None:
    organizer, identity = published(sign_in, 605)
    first, second = (sign_in(make_phone(number)) for number in (606, 607))
    path = f"{LIST}/{identity}/registration"
    assert post(path, organizer).status_code == 403
    assert post(path, first, ACKNOWLEDGEMENT).status_code == 204
    assert post(path, first).status_code == 204
    assert WorkshopRegistration.objects.count() == 1
    assert post(path, second, ACKNOWLEDGEMENT).json() == {"detail": "workshop_full"}
    assert get(MY, second).json()["count"] == 0
    assert get(MY, organizer).status_code == 403
    assert get(LIST, second).json()["items"][0]["registered"] is False
    assert get(LIST, first).json()["items"][0]["seats_remaining"] == 0
    app = Client()
    assert app.delete(path, **bearer(second)).status_code == 404
    assert app.delete(path, **bearer(first)).status_code == 204
    assert post(path, second, ACKNOWLEDGEMENT).status_code == 204
    assert get(MY, first).json()["items"][0]["status"] == "cancelled"
    assert get(MY, second).json()["items"][0]["status"] == "reserved"


def test_workshop_withdrawal_preserves_client_cancellation_record(
    sign_in: Callable[..., str],
) -> None:
    organizer, identity = published(sign_in, 608)
    client = sign_in(make_phone(609))
    path = f"{LIST}/{identity}/registration"
    assert post(path, client, ACKNOWLEDGEMENT).status_code == 204
    app = Client()
    publication = f"{OWN}/{identity}/publish"
    assert app.delete(publication, **bearer(organizer)).status_code == 204
    assert get(LIST, client).json()["count"] == 0
    assert get(MY, client).json()["items"][0]["status"] == "withdrawn"
    assert post(publication, organizer).status_code == 409
    assert app.delete("/api/me", **bearer(organizer)).status_code == 204
    assert get(MY, client).json()["items"][0]["title"] == "کارگاه نمونه"
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not Workshop.objects.exists() and not WorkshopRegistration.objects.exists()


def test_joining_instructions_follow_the_active_registration(sign_in: Callable[..., str]) -> None:
    organizer, identity = published(sign_in, 614)
    client, other = (sign_in(make_phone(number)) for number in (615, 616))
    own = f"{OWN}/{identity}/instructions"
    instructions = f"{LIST}/{identity}/instructions"
    registration = f"{LIST}/{identity}/registration"
    text = "برای کارگاه ساختگی به اتاق نمونه بروید."
    app = Client()
    saved = app.put(own, {"text": text}, "application/json", **bearer(organizer))
    assert saved.status_code == 204
    value = Workshop.objects.get(pk=identity).instructions_ct
    assert value and text.encode() not in bytes(value)
    assert get(own, organizer).json()["text"] == text
    assert get(instructions, client).status_code == 404
    assert post(registration, client, ACKNOWLEDGEMENT).status_code == 204
    assert get(instructions, other).status_code == 404
    opened = get(instructions, client)
    assert opened.status_code == 200 and opened["Cache-Control"] == "no-store"
    assert opened.json()["text"] == text
    assert AccessLog.objects.filter(
        purpose=Purpose.WORKSHOP_INSTRUCTIONS, actor__role="client"
    ).exists()
    assert text not in get(LIST, client).content.decode()
    assert text not in get(MY, client).content.decode()
    assert app.delete(registration, **bearer(client)).status_code == 204
    assert get(instructions, client).status_code == 404
    assert post(registration, client, ACKNOWLEDGEMENT).status_code == 204
    past = timezone.now() - timedelta(days=1)
    Workshop.objects.filter(pk=identity).update(start_at=past, end_at=past + timedelta(hours=1))
    assert get(instructions, client).status_code == 404
    assert app.delete("/api/me", **bearer(organizer)).status_code == 204
    assert Workshop.objects.get(pk=identity).instructions_ct is None
    assert get(instructions, client).status_code == 404


def test_workshop_attendance_codes_are_scoped_and_idempotent(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 624)
    other_organizer, other_identity = published(sign_in, 625)
    client, stranger = (sign_in(make_phone(number)) for number in (626, 627))
    reservation = f"{LIST}/{identity}/registration"
    code_path = f"{LIST}/{identity}/attendance-code"
    submit = f"{OWN}/{identity}/attendance"
    assert post(reservation, client, ACKNOWLEDGEMENT).status_code == 204
    assert post(code_path, client).status_code == 404
    start = Workshop.objects.get(pk=identity).start_at
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=10))
    issued = post(code_path, client)
    assert issued.status_code == 200 and issued["Cache-Control"] == "no-store"
    code = issued.json()["code"]
    assert post(code_path, client).json()["code"] == code
    assert post(code_path, stranger).status_code == 404
    assert post(submit, other_organizer, {"code": code}).status_code == 404
    assert (
        post(f"{OWN}/{other_identity}/attendance", other_organizer, {"code": code}).status_code
        == 404
    )
    assert post(submit, client, {"code": code}).status_code == 403
    assert post(submit, organizer, {"code": "0000000000000000"}).status_code == 404
    assert post(submit, organizer, {"code": code}).status_code == 204
    seat = WorkshopRegistration.objects.get(workshop_id=identity)
    assert seat.attended_at is not None and code.encode() not in bytes(seat.code_ct or b"")
    first = seat.attended_at
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=15))
    assert post(submit, organizer, {"code": code}).status_code == 204
    seat.refresh_from_db()
    assert seat.attended_at == first
    assert get(MY, client).json()["items"][0]["attended_at"]
    assert get(MY, stranger).json()["items"] == []
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(hours=2))
    assert post(code_path, client).status_code == 404
    assert post(submit, organizer, {"code": code}).status_code == 404


def test_certificate_requires_ended_workshop_and_recorded_attendance(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 628)
    client, stranger = (sign_in(make_phone(number)) for number in (629, 630))
    path = f"{LIST}/{identity}/attendance-certificate"
    assert post(f"{LIST}/{identity}/registration", client, ACKNOWLEDGEMENT).status_code == 204
    workshop = Workshop.objects.get(pk=identity)
    assert get(path, client).status_code == 404
    seat = WorkshopRegistration.objects.get(workshop=workshop)
    WorkshopRegistration.objects.filter(pk=seat.pk).update(attended_at=workshop.start_at)
    assert get(path, client).status_code == 404
    monkeypatch.setattr(timezone, "now", lambda: workshop.end_at + timedelta(minutes=1))
    result = get(path, client)
    assert result.status_code == 200 and result["Cache-Control"] == "no-store"
    expected = result.json()
    assert expected["title"] == workshop.title and len(expected["reference"]) == 24
    assert set(expected) == {"title", "start_at", "attended_at", "reference"}
    assert get(path, client).json() == expected
    assert get(path, stranger).status_code == 404
    assert get(path, organizer).status_code == 403


def test_workshop_rating_requires_completed_attendance_and_stays_private(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 676)
    client, stranger = (sign_in(make_phone(number)) for number in (677, 678))
    assert post(f"{LIST}/{identity}/registration", client, ACKNOWLEDGEMENT).status_code == 204
    path = f"{LIST}/{identity}/feedback"
    app = Client()

    def save(payload: dict[str, int | str]) -> int:
        return app.put(path, payload, "application/json", **bearer(client)).status_code

    workshop = Workshop.objects.get(pk=identity)
    assert get(path, client).status_code == 404
    seat = WorkshopRegistration.objects.get(workshop=workshop)
    WorkshopRegistration.objects.filter(pk=seat.pk).update(attended_at=workshop.start_at)
    assert save({"score": 3}) == 404
    monkeypatch.setattr(timezone, "now", lambda: workshop.end_at + timedelta(minutes=1))
    assert get(path, client).json() == {"score": None}
    assert save({"score": 0}) == 422
    assert save({"score": "4"}) == 422
    assert save({"score": 4}) == 204
    response = get(path, client)
    assert response["Cache-Control"] == "no-store"
    assert response.json() == {"score": 4}
    seat.refresh_from_db()
    assert seat.feedback_ct is not None and len(seat.feedback_ct) > 1
    assert get(path, organizer).status_code == 403
    assert get(path, stranger).status_code == 404
    assert "feedback_ct" not in get(MY, client).json()["items"][0]
    assert save({"score": 5}) == 204
    assert get(path, client).json() == {"score": 5}
    assert app.delete(path, **bearer(stranger)).status_code == 404
    assert app.delete(path, **bearer(client)).status_code == 204
    assert get(path, client).json() == {"score": None}
    assert save({"score": 5}) == 204
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not WorkshopRegistration.objects.filter(pk=seat.pk).exists()


def test_workshop_handouts_stay_private_before_and_after_attendance(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer, identity = published(sign_in, 682)
    other_organizer, _ = published(sign_in, 683)
    client, stranger = (sign_in(make_phone(number)) for number in (684, 685))
    private = f"{LIST}/{identity}/handout"
    editor = f"{OWN}/{identity}/handout"
    reservation = f"{LIST}/{identity}/registration"
    handout = {"text": "تمرین آموزشی ساختگی\nبخش دوم برگهٔ تمرین"}
    app = Client()
    assert (
        app.put(editor, handout, "application/json", **bearer(other_organizer)).status_code == 404
    )
    assert app.put(editor, handout, "application/json", **bearer(organizer)).status_code == 204
    workshop = Workshop.objects.get(pk=identity)
    assert handout["text"].encode() not in bytes(workshop.handout_ct or b"")
    assert get(private, client).status_code == 404
    assert post(reservation, client, ACKNOWLEDGEMENT).status_code == 204
    assert get(private, stranger).status_code == 404
    response = get(private, client)
    assert response["Cache-Control"] == "no-store"
    assert response.json() == handout
    assert handout["text"] not in str(get(LIST, client).json())
    assert app.delete(reservation, **bearer(client)).status_code == 204
    assert get(private, client).status_code == 404
    assert post(reservation, client, ACKNOWLEDGEMENT).status_code == 204
    monkeypatch.setattr(timezone, "now", lambda: workshop.end_at + timedelta(minutes=1))
    assert get(private, client).status_code == 404
    WorkshopRegistration.objects.filter(workshop=workshop).update(attended_at=workshop.start_at)
    assert get(private, client).json() == handout
    assert app.delete(f"{OWN}/{identity}/publish", **bearer(organizer)).status_code == 204
    assert get(private, client).status_code == 404
    assert get(editor, organizer).json() == handout
    assert app.delete("/api/me", **bearer(organizer)).status_code == 204
    assert Workshop.objects.get(pk=identity).handout_ct is None


def test_workshop_follow_up_is_attendee_only_and_versioned(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    organizer, identity = published(sign_in, 770)
    client, stranger = (sign_in(make_phone(number)) for number in (771, 772))
    follow_up = f"{LIST}/{identity}/handout/follow-up"
    editor = f"{OWN}/{identity}/handout"
    original = {"text": "تمرین نمونه"}
    app = Client()
    assert app.put(editor, original, "application/json", **bearer(organizer)).status_code == 204
    assert post(f"{LIST}/{identity}/registration", client, ACKNOWLEDGEMENT).status_code == 204
    assert get(follow_up, client).status_code == 404
    workshop = Workshop.objects.get(pk=identity)
    monkeypatch.setattr(timezone, "now", lambda: workshop.end_at + timedelta(minutes=1))
    assert get(follow_up, client).status_code == 404
    WorkshopRegistration.objects.filter(workshop=workshop).update(attended_at=workshop.start_at)
    assert get(follow_up, stranger).status_code == 404
    assert get(follow_up, organizer).status_code == 403
    opened = get(follow_up, client)
    assert opened.status_code == 200 and opened["Cache-Control"] == "no-store"
    handout = opened.json()
    assert handout["text"] == original["text"] and handout["completed"] is False
    revision = handout["revision"]

    def complete(current: str, done: bool = True) -> int:
        return app.put(
            follow_up,
            {"revision": current, "completed": done},
            "application/json",
            **bearer(client),
        ).status_code

    assert complete(revision) == 204
    assert complete(revision) == 204
    assert get(follow_up, client).json()["completed"] is True
    assert "completed" not in get(editor, organizer).json()

    def set_deadline(value: str | None) -> int:
        payload = original | {"due_on": value}
        return app.put(editor, payload, "application/json", **bearer(organizer)).status_code

    past = (workshop.end_at - timedelta(days=2)).date().isoformat()
    assert set_deadline(past) == 409
    due = (workshop.end_at + timedelta(days=3)).date().isoformat()
    assert set_deadline(due) == 204
    assert get(editor, organizer).json()["due_on"] == due
    dated = get(follow_up, client).json()
    assert dated["due_on"] == due and dated["completed"] is True and dated["revision"] == revision
    assert set_deadline(None) == 204
    assert "due_on" not in get(follow_up, client).json()
    assert set_deadline(due) == 204
    edited = {"text": "تمرین بازبینی‌شده"}
    assert app.put(editor, edited, "application/json", **bearer(organizer)).status_code == 204
    revised = get(follow_up, client).json()
    assert revised["text"] == edited["text"] and revised["revision"] != revision
    assert revised["due_on"] == due
    assert revised["completed"] is False and complete(revision) == 409
    assert complete(revised["revision"]) == 204
    assert complete(revised["revision"], done=False) == 204
    assert get(follow_up, client).json()["completed"] is False
    assert app.put(editor, {"text": ""}, "application/json", **bearer(organizer)).status_code == 204
    assert "due_on" not in get(follow_up, client).json()
    assert app.delete(f"{OWN}/{identity}/publish", **bearer(organizer)).status_code == 204
    assert get(follow_up, client).status_code == 404


def test_moving_draft_workshop_past_deadline_clears_it(sign_in: Callable[..., str]) -> None:
    organizer, identity = published(sign_in, 1824)
    workshop = Workshop.objects.get(pk=identity)
    item = f"{OWN}/{identity}"
    handout = f"{item}/handout"
    app = Client()
    assert app.delete(f"{item}/publish", **bearer(organizer)).status_code == 204
    text = "تمرین گروهی ساختگی"
    due = (workshop.end_at + timedelta(days=1)).date().isoformat()
    payload = {"text": text, "due_on": due}
    assert app.put(handout, payload, "application/json", **bearer(organizer)).status_code == 204
    rescheduled = {
        "title": workshop.title,
        "description": workshop.description,
        "delivery": workshop.delivery,
        "start_at": (workshop.start_at + timedelta(days=3)).isoformat(),
        "end_at": (workshop.end_at + timedelta(days=3)).isoformat(),
        "capacity": workshop.capacity,
    }
    assert app.put(item, rescheduled, "application/json", **bearer(organizer)).status_code == 204
    assert get(handout, organizer).json() == {"text": text}


def test_history_filters_to_active_or_finished_attended_registrations(
    sign_in: Callable[..., str],
) -> None:
    organizer, active = published(sign_in, 1830)
    client = sign_in(make_phone(1831))
    other = sign_in(make_phone(1832))
    _, finished = published(sign_in, 1833)
    _, withdrawn = published(sign_in, 1834)
    _, cancelled = published(sign_in, 1835)
    _, missed = published(sign_in, 1836)
    for identity in (active, finished, withdrawn, cancelled, missed):
        assert post(f"{LIST}/{identity}/registration", client, ACKNOWLEDGEMENT).status_code == 204
    app = Client()
    assert app.delete(f"{LIST}/{cancelled}/registration", **bearer(client)).status_code == 204
    now = timezone.now()
    ended_ids = (finished, withdrawn, missed)
    Workshop.objects.filter(pk__in=ended_ids).update(
        start_at=now - timedelta(hours=2), end_at=now - timedelta(hours=1)
    )
    Workshop.objects.filter(pk=withdrawn).update(published_at=None)
    WorkshopRegistration.objects.filter(workshop_id__in=(finished, withdrawn)).update(
        attended_at=now - timedelta(hours=2)
    )
    old = Workshop.objects.get(pk=missed)
    learner = WorkshopRegistration.objects.get(workshop=old).client
    extra = Workshop.objects.bulk_create(
        [
            Workshop(
                organizer_id=old.organizer_id,
                title="کارگاه ساختگی",
                description=old.description,
                delivery=old.delivery,
                start_at=old.start_at,
                end_at=old.end_at,
                capacity=old.capacity,
                published_at=old.published_at,
            )
            for _ in range(21)
        ]
    )
    WorkshopRegistration.objects.bulk_create(
        [WorkshopRegistration(workshop=item, client=learner) for item in extra]
    )
    unfiltered = get(MY, client).json()
    assert unfiltered["count"] == 26
    assert all(item["workshop_id"] != finished for item in unfiltered["items"])
    upcoming = get(f"{MY}?view=active", client)
    assert upcoming["Cache-Control"] == "no-store"
    assert [item["workshop_id"] for item in upcoming.json()["items"]] == [active]
    attended = get(f"{MY}?view=attended", client)
    assert [item["workshop_id"] for item in attended.json()["items"]] == [finished]
    assert attended.json()["count"] == 1
    assert get(f"{MY}?view=attended", other).json()["count"] == 0
    assert get(f"{MY}?view=active", organizer).status_code == 403
    assert get(f"{MY}?view=unknown", client).status_code == 422


def test_workshop_reservation_records_current_participation_rules(
    sign_in: Callable[..., str],
) -> None:
    _, identity = published(sign_in, 754)
    client = sign_in(make_phone(755))
    other = sign_in(make_phone(756))
    path = f"{LIST}/{identity}/registration"
    assert get(f"{LIST}/participation-rules", client).json()["version"] == PARTICIPATION_VERSION
    assert post(path, client).status_code == 422
    assert post(path, client, {"version": "old-version"}).status_code == 422
    assert not WorkshopRegistration.objects.filter(workshop_id=identity).exists()
    assert post(path, client, ACKNOWLEDGEMENT).status_code == 204
    seat = WorkshopRegistration.objects.get(workshop_id=identity)
    assert seat.participation_version == PARTICIPATION_VERSION
    assert seat.participation_at is not None
    assert get(MY, client).json()["items"][0]["participation_at"]
    assert get(MY, other).json()["items"] == []
    assert Client().delete(path, **bearer(client)).status_code == 204
    seat.refresh_from_db()
    assert seat.participation_version == PARTICIPATION_VERSION
    assert post(path, client).status_code == 422
    WorkshopRegistration.objects.filter(pk=seat.pk).update(
        participation_version="", participation_at=None, cancelled_at=None
    )
    assert post(path, client).status_code == 204
    assert get(MY, client).json()["items"][0]["participation_at"] is None


def test_workshop_breakout_round_is_scoped_to_live_assigned_groups(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    organizer = therapist(sign_in, 955)
    attendee = sign_in(make_phone(956))
    outsider = sign_in(make_phone(957))
    other_organizer = therapist(sign_in, 958)
    now = timezone.now().replace(microsecond=0)
    start = now + timedelta(minutes=5)
    identity = post(
        OWN,
        organizer,
        {
            "title": "کارگاه گروهی ساختگی",
            "description": "معرفی نمونه",
            "delivery": "online",
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(minutes=12)).isoformat(),
            "capacity": 2,
            "group_size": 2,
        },
    ).json()["id"]
    assert post(f"{OWN}/{identity}/publish", organizer).status_code == 204
    assert post(f"{LIST}/{identity}/registration", attendee, ACKNOWLEDGEMENT).status_code == 204
    owner = f"{OWN}/{identity}/breakout-round"
    participant = f"{LIST}/{identity}/breakout-round"
    assert post(owner, organizer, {"minutes": 15}).status_code == 409
    assert get(participant, attendee).json()["ends_at"] is None
    assert get(participant, outsider).status_code == 404
    monkeypatch.setattr(timezone, "now", lambda: start)
    assert post(owner, other_organizer, {"minutes": 15}).status_code == 404
    assert post(owner, organizer, {"minutes": 90}).status_code == 422
    assert post(owner, organizer, {"minutes": 15}).status_code == 204
    round_state = get(owner, organizer)
    assert round_state["Cache-Control"] == "no-store"
    assert round_state.json()["can_start"] is False
    visible = get(participant, attendee)
    assert visible["Cache-Control"] == "no-store"
    ends_at = Workshop.objects.get(pk=identity).breakout_round_ends_at
    assert ends_at == start + timedelta(minutes=12)
    assert visible.json()["ends_at"] == round_state.json()["ends_at"]
    assert post(owner, organizer, {"minutes": 5}).status_code == 204
    assert Workshop.objects.get(pk=identity).breakout_round_ends_at == ends_at
    app = Client()
    assert app.delete(owner, **bearer(organizer)).status_code == 204
    assert get(participant, attendee).json()["ends_at"] is None
    assert post(owner, organizer, {"minutes": 5}).status_code == 204
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=5))
    assert get(participant, attendee).json()["ends_at"] is None
    assert get(owner, organizer).json()["can_start"] is True
