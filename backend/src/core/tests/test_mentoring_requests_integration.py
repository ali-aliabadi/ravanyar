import base64
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import Account, MentorRequest
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("livekit_rooms"),
]
LEARNER = "/api/me/mentoring-requests"
MENTOR = "/api/therapist/mentoring-requests"


def test_academic_session_requests_stay_between_the_participants(
    sign_in: Callable[..., str],
) -> None:
    mentor = therapist(sign_in, 703)
    other = therapist(sign_in, 704)
    learner = sign_in(make_phone(705))
    stranger = sign_in(make_phone(706))
    app = Client()

    def listing(token: str, topics: list[str]) -> int:
        return app.put(
            "/api/therapist/mentoring", {"topics": topics}, "application/json", **bearer(token)
        ).status_code

    assert listing(mentor, ["case_study"]) == 204
    (record,) = get("/api/academic-mentors", learner).json()["items"]
    fields = {"mentor_id": record["id"], "topic": "case_study"}
    assert post(LEARNER, learner, fields | {"topic": "study_skills"}).status_code == 404
    assert post(LEARNER, mentor, fields).status_code == 403
    sent = post(LEARNER, learner, fields)
    assert sent.status_code == 201
    identity = sent.json()["id"]
    assert post(LEARNER, learner, fields).json()["id"] == identity
    assert MentorRequest.objects.count() == 1
    assert get(LEARNER, stranger).json()["items"] == []
    assert get(MENTOR, other).json()["items"] == []
    inbox = get(MENTOR, mentor)
    assert inbox["Cache-Control"] == "no-store"
    (request,) = inbox.json()["items"]
    assert set(request) == {"id", "topic", "status", "created_at", "proposed_start", "confirmed_at"}
    assert request["proposed_start"] is None
    assert request["status"] == "pending"
    reply = f"{MENTOR}/{identity}/reply"
    assert post(reply, other, {"accepted": True}).status_code == 404
    assert post(reply, learner, {"accepted": True}).status_code == 403
    assert listing(mentor, []) == 204
    assert post(reply, mentor, {"accepted": True}).status_code == 404
    assert post(reply, mentor, {"accepted": False}).status_code == 204
    assert get(LEARNER, learner).json()["items"][0]["status"] == "declined"
    assert listing(mentor, ["case_study"]) == 204
    second = post(LEARNER, learner, fields).json()["id"]
    assert post(f"{MENTOR}/{second}/reply", mentor, {"accepted": True}).status_code == 204
    assert app.delete(f"{LEARNER}/{second}", **bearer(stranger)).status_code == 404
    assert app.delete(f"{LEARNER}/{second}", **bearer(learner)).status_code == 204
    assert get(LEARNER, learner).json()["items"][0]["status"] == "withdrawn"
    assert app.delete("/api/me", **bearer(mentor)).status_code == 204
    assert not MentorRequest.objects.exists()


def test_academic_time_proposal_is_private_and_follows_request_state(
    sign_in: Callable[..., str],
) -> None:
    mentor = therapist(sign_in, 754)
    other = therapist(sign_in, 755)
    learner = sign_in(make_phone(756))
    app = Client()
    listing = "/api/therapist/mentoring"
    topics = {"topics": ["case_study"]}
    assert app.put(listing, topics, "application/json", **bearer(mentor)).status_code == 204
    (listed,) = get("/api/academic-mentors", learner).json()["items"]
    request = post(LEARNER, learner, {"mentor_id": listed["id"], "topic": "case_study"})
    identity = request.json()["id"]
    path = f"{MENTOR}/{identity}"
    start = (timezone.now() + timedelta(days=2)).replace(microsecond=0)

    def propose(token: str, value: str | None) -> int:
        return app.put(
            f"{path}/proposal", {"start_at": value}, "application/json", **bearer(token)
        ).status_code

    assert propose(learner, start.isoformat()) == 403
    assert propose(other, start.isoformat()) == 404
    assert propose(mentor, start.isoformat()) == 409

    assert post(f"{path}/reply", mentor, {"accepted": True}).status_code == 204
    assert propose(mentor, start.replace(tzinfo=None).isoformat()) == 422
    assert propose(mentor, (start - timedelta(days=3)).isoformat()) == 422
    assert propose(mentor, (start + timedelta(days=61)).isoformat()) == 422
    for value in (start, start + timedelta(days=1)):
        assert propose(mentor, value.isoformat()) == 204
        row = get(LEARNER, learner).json()["items"][0]
        assert row["status"] == "accepted"
        assert datetime.fromisoformat(row["proposed_start"]) == value
    assert get(MENTOR, other).json()["items"] == []
    assert app.put(listing, {"topics": []}, "application/json", **bearer(mentor)).status_code == 204
    assert propose(mentor, start.isoformat()) == 404
    assert propose(mentor, None) == 204
    assert get(LEARNER, learner).json()["items"][0]["proposed_start"] is None
    assert app.put(listing, topics, "application/json", **bearer(mentor)).status_code == 204
    assert propose(mentor, start.isoformat()) == 204
    assert app.delete(f"{LEARNER}/{identity}", **bearer(learner)).status_code == 204
    assert get(MENTOR, mentor).json()["items"][0]["proposed_start"] is None
    assert propose(mentor, start.isoformat()) == 409


def test_academic_time_confirmation_rejects_stale_and_conflicting_times(
    sign_in: Callable[..., str],
) -> None:
    mentor = therapist(sign_in, 757)
    second_mentor = therapist(sign_in, 758)
    learner = sign_in(make_phone(759))
    second_learner = sign_in(make_phone(760))
    app = Client()
    for account in (mentor, second_mentor):
        assert (
            app.put(
                "/api/therapist/mentoring",
                {"topics": ["case_study"]},
                "application/json",
                **bearer(account),
            ).status_code
            == 204
        )
    mentor_id = Account.objects.get(phone_index=blind_index(make_phone(757))).pk
    second_mentor_id = Account.objects.get(phone_index=blind_index(make_phone(758))).pk
    start = (timezone.now() + timedelta(days=2)).replace(microsecond=0)

    def suggest(sender: str, teacher: str, teacher_id: str, when: datetime) -> str:
        created = post(LEARNER, sender, {"mentor_id": teacher_id, "topic": "case_study"})
        assert created.status_code == 201
        identity: str = created.json()["id"]
        assert post(f"{MENTOR}/{identity}/reply", teacher, {"accepted": True}).status_code == 204
        assert (
            app.put(
                f"{MENTOR}/{identity}/proposal",
                {"start_at": when.isoformat()},
                "application/json",
                **bearer(teacher),
            ).status_code
            == 204
        )
        return identity

    def confirm(sender: str, identity: str, value: datetime) -> int:
        status: int = post(
            f"{LEARNER}/{identity}/confirmation", sender, {"start_at": value.isoformat()}
        ).status_code
        return status

    first = suggest(learner, mentor, str(mentor_id), start)
    second = suggest(second_learner, mentor, str(mentor_id), start + timedelta(minutes=15))
    third = suggest(learner, second_mentor, str(second_mentor_id), start)
    assert confirm(second_learner, first, start) == 404
    assert confirm(learner, first, start + timedelta(minutes=15)) == 409
    clinical = "/api/therapist/slots"
    slot = post(clinical, mentor, {"start_at": (start - timedelta(minutes=30)).isoformat()})
    assert slot.status_code == 201
    assert confirm(learner, first, start) == 422
    assert app.delete(f"{clinical}/{slot.json()['id']}", **bearer(mentor)).status_code == 204
    assert confirm(learner, first, start) == 204
    confirmed = get(MENTOR, mentor).json()["items"]
    timestamp = next(row["confirmed_at"] for row in confirmed if row["id"] == first)
    assert timestamp
    assert confirm(learner, first, start) == 204
    sent = get(LEARNER, learner).json()["items"]
    assert next(row["confirmed_at"] for row in sent if row["id"] == first) == timestamp
    assert confirm(second_learner, second, start + timedelta(minutes=15)) == 422
    assert confirm(learner, third, start) == 422
    assert post(clinical, mentor, {"start_at": start.isoformat()}).status_code == 422
    assert (
        post(
            f"{MENTOR}/{first}/cancel-confirmation", mentor, {"start_at": start.isoformat()}
        ).status_code
        == 204
    )
    assert confirm(learner, first, start) == 409
    assert confirm(second_learner, second, start + timedelta(minutes=15)) == 204


def test_academic_calendar_is_private_and_requires_confirmation(
    sign_in: Callable[..., str],
) -> None:
    mentor = therapist(sign_in, 761)
    learner = sign_in(make_phone(762))
    other = sign_in(make_phone(763))
    app = Client()
    assert (
        app.put(
            "/api/therapist/mentoring",
            {"topics": ["case_study"]},
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    (listed,) = get("/api/academic-mentors", learner).json()["items"]
    identity = post(LEARNER, learner, {"mentor_id": listed["id"], "topic": "case_study"}).json()[
        "id"
    ]
    path = f"/api/mentoring-requests/{identity}/calendar"
    assert app.get(path).status_code == 401
    assert get(path, other).status_code == 404
    assert get(path, learner).status_code == 409
    assert post(f"{MENTOR}/{identity}/reply", mentor, {"accepted": True}).status_code == 204
    start = (timezone.now() + timedelta(days=2)).astimezone(UTC).replace(microsecond=0)
    proposal = {"start_at": start.isoformat()}
    assert (
        app.put(
            f"{MENTOR}/{identity}/proposal",
            proposal,
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    assert get(path, mentor).status_code == 409
    assert post(f"{LEARNER}/{identity}/confirmation", learner, proposal).status_code == 204
    content = get(path, learner)
    assert content.status_code == 200
    assert content["Cache-Control"] == "no-store"
    assert content["Content-Type"].startswith("text/calendar")
    assert 'filename="academic-session.ics"' in content["Content-Disposition"]
    body = content.content.decode()
    assert f"DTSTART:{start:%Y%m%dT%H%M%SZ}\r\n" in body
    end = start + timedelta(minutes=30)
    assert f"DTEND:{end:%Y%m%dT%H%M%SZ}\r\n" in body
    assert "SUMMARY:Study session\r\nCLASS:PRIVATE\r\n" in body
    assert "TRIGGER:-PT30M\r\n" in body
    assert "TRIGGER:PT0S\r\n" in get(f"{path}?minutes_before=0", learner).content.decode()
    assert "TRIGGER:-PT60M\r\n" in get(f"{path}?minutes_before=60", mentor).content.decode()
    assert get(f"{path}?minutes_before=121", learner).status_code == 422
    assert get(f"{path}?minutes_before=60", other).status_code == 404
    assert all(value not in body for value in (identity, listed["id"], "case_study"))
    assert get(path, learner).content == content.content
    mentor_file = get(path, mentor)
    assert mentor_file.status_code == 200
    assert mentor_file.content != content.content
    assert get(path, other).status_code == 404
    assert app.delete(f"{LEARNER}/{identity}", **bearer(learner)).status_code == 204
    assert get(path, mentor).status_code == 409


def test_academic_call_accepts_only_participants_in_the_confirmed_window(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    mentor = therapist(sign_in, 767)
    learner = sign_in(make_phone(768))
    unrelated = sign_in(make_phone(769))
    app = Client()
    assert (
        app.put(
            "/api/therapist/mentoring",
            {"topics": ["case_study"]},
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    (listed,) = get("/api/academic-mentors", learner).json()["items"]
    identity = post(LEARNER, learner, {"mentor_id": listed["id"], "topic": "case_study"}).json()[
        "id"
    ]
    path = f"/api/mentoring-requests/{identity}/call"
    assert app.get(path).status_code == 401
    assert get(path, unrelated).status_code == 404
    assert get(path, learner).status_code == 409
    assert post(f"{MENTOR}/{identity}/reply", mentor, {"accepted": True}).status_code == 204

    def schedule(start: datetime) -> None:
        data = {"start_at": start.isoformat()}
        assert (
            app.put(
                f"{MENTOR}/{identity}/proposal", data, "application/json", **bearer(mentor)
            ).status_code
            == 204
        )
        assert post(f"{LEARNER}/{identity}/confirmation", learner, data).status_code == 204

    future = timezone.now() + timedelta(hours=1)
    schedule(future)
    assert get(path, mentor).status_code == 409
    cancel = f"{MENTOR}/{identity}/cancel-confirmation"
    assert post(cancel, mentor, {"start_at": future.isoformat()}).status_code == 204
    start = (timezone.now() + timedelta(minutes=2)).replace(microsecond=0)
    schedule(start)

    def claims(actor: str, role: str) -> str:
        joined = get(path, actor)
        assert joined.status_code == 200 and joined["Cache-Control"] == "no-store"
        payload = joined.json()
        assert payload["role"] == role and payload["assistant"] is False
        assert datetime.fromisoformat(payload["closes_at"]) == start + timedelta(minutes=30)
        encoded = payload["token"].split(".")[1]
        decoded = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
        assert decoded["sub"] == role
        assert decoded["video"]["roomJoin"] is True
        stamp = int(timezone.now().timestamp())
        assert stamp < decoded["exp"] <= stamp + 90
        room: str = decoded["video"]["room"]
        return room

    first_room = claims(learner, "learner")
    assert first_room == claims(mentor, "mentor") and first_room != identity
    closed: list[str] = []
    monkeypatch.setattr("core.rooms.end_room", lambda room: closed.append(str(room)))
    with django_capture_on_commit_callbacks(execute=True):
        assert post(cancel, mentor, {"start_at": start.isoformat()}).status_code == 204
    assert closed == [first_room]
    assert get(path, learner).status_code == 409
    schedule(start)
    assert claims(learner, "learner") != first_room


def test_ended_academic_session_keeps_history_and_releases_new_request(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    mentor = therapist(sign_in, 938)
    learner = sign_in(make_phone(939))
    app = Client()
    assert (
        app.put(
            "/api/therapist/mentoring",
            {"topics": ["case_study"]},
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    listed = get("/api/academic-mentors", learner).json()["items"][0]["id"]
    fields = {"mentor_id": listed, "topic": "case_study"}
    first = post(LEARNER, learner, fields).json()["id"]
    assert post(f"{MENTOR}/{first}/reply", mentor, {"accepted": True}).status_code == 204
    start = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
    time = {"start_at": start.isoformat()}
    assert (
        app.put(
            f"{MENTOR}/{first}/proposal", time, "application/json", **bearer(mentor)
        ).status_code
        == 204
    )
    assert post(f"{LEARNER}/{first}/confirmation", learner, time).status_code == 204
    assert post(LEARNER, learner, fields).json()["id"] == first
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=30))
    past = get(LEARNER, learner).json()["items"][0]
    assert past["status"] == "ended" and past["confirmed_at"] is not None
    assert get(MENTOR, mentor).json()["items"][0]["status"] == "ended"
    assert post(f"{MENTOR}/{first}/cancel-confirmation", mentor, time).status_code == 409
    assert app.delete(f"{LEARNER}/{first}", **bearer(learner)).status_code == 409
    second = post(LEARNER, learner, fields).json()["id"]
    assert first != second
    assert post(LEARNER, learner, fields).json()["id"] == second
    history = {row["id"]: row for row in get(LEARNER, learner).json()["items"]}
    assert history[first] == past and history[second]["status"] == "pending"
    assert get(f"/api/mentoring-requests/{first}/call", learner).status_code == 409


def test_academic_feedback_is_encrypted_and_shared_only_with_the_learner(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    mentor = therapist(sign_in, 940)
    outsider = therapist(sign_in, 941)
    learner = sign_in(make_phone(942))
    app = Client()
    assert (
        app.put(
            "/api/therapist/mentoring",
            {"topics": ["case_study"]},
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    listed = get("/api/academic-mentors", learner).json()["items"][0]["id"]
    identity = post(LEARNER, learner, {"mentor_id": listed, "topic": "case_study"}).json()["id"]
    assert post(f"{MENTOR}/{identity}/reply", mentor, {"accepted": True}).status_code == 204
    start = timezone.now().replace(microsecond=0)
    MentorRequest.objects.filter(pk=identity).update(proposed_start=start, confirmed_at=start)
    path = f"/api/mentoring-requests/{identity}/feedback"
    data = {"next_step": "practice"}
    assert app.put(path, data, "application/json", **bearer(mentor)).status_code == 409
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=30))
    assert get(path, outsider).status_code == 404
    assert app.put(path, data, "application/json", **bearer(learner)).status_code == 403
    assert app.put(path, data, "application/json", **bearer(outsider)).status_code == 404
    assert get(path, learner).json()["next_step"] is None
    assert app.put(path, data, "application/json", **bearer(mentor)).status_code == 204
    receipt = get(path, learner)
    assert receipt["Cache-Control"] == "no-store"
    assert receipt.json()["next_step"] == "practice" and receipt.json()["published_at"]
    row = MentorRequest.objects.get(pk=identity)
    assert row.feedback_ct is not None and b"practice" not in bytes(row.feedback_ct)
    assert app.delete(path, **bearer(learner)).status_code == 403
    assert app.delete(path, **bearer(mentor)).status_code == 204
    assert get(path, learner).json()["next_step"] is None


def test_academic_progress_is_learner_only_and_binds_to_current_feedback(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    mentor = therapist(sign_in, 943)
    learner = sign_in(make_phone(944))
    app = Client()
    assert (
        app.put(
            "/api/therapist/mentoring",
            {"topics": ["case_study"]},
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    listed = get("/api/academic-mentors", learner).json()["items"][0]["id"]
    identity = post(LEARNER, learner, {"mentor_id": listed, "topic": "case_study"}).json()["id"]
    assert post(f"{MENTOR}/{identity}/reply", mentor, {"accepted": True}).status_code == 204
    start = timezone.now().replace(microsecond=0)
    MentorRequest.objects.filter(pk=identity).update(proposed_start=start, confirmed_at=start)
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=30))
    path = f"/api/mentoring-requests/{identity}/feedback"
    progress = f"{path}/progress"
    assert (
        app.put(path, {"next_step": "practice"}, "application/json", **bearer(mentor)).status_code
        == 204
    )
    revision = get(path, learner).json()["revision"]
    choice = {"revision": revision, "progress": "done"}
    assert app.put(progress, choice, "application/json", **bearer(mentor)).status_code == 403
    assert app.put(progress, choice, "application/json", **bearer(learner)).status_code == 204
    assert get(path, learner).json()["progress"] == "done"
    assert get(path, mentor).json()["progress"] is None
    assert get(path, mentor).json()["revision"] is None
    assert (
        app.put(path, {"next_step": "practice"}, "application/json", **bearer(mentor)).status_code
        == 204
    )
    assert get(path, learner).json()["progress"] == "done"
    row = MentorRequest.objects.get(pk=identity)
    assert row.learner_progress_ct is not None and b"done" not in bytes(row.learner_progress_ct)
    assert (
        app.put(
            path, {"next_step": "review_material"}, "application/json", **bearer(mentor)
        ).status_code
        == 204
    )
    updated = get(path, learner).json()
    assert updated["progress"] is None and updated["revision"] != revision
    assert app.put(progress, choice, "application/json", **bearer(learner)).status_code == 422
    assert (
        app.put(
            progress,
            {"revision": updated["revision"], "progress": "started"},
            "application/json",
            **bearer(learner),
        ).status_code
        == 204
    )
    assert (
        app.put(
            progress,
            {"revision": updated["revision"], "progress": None},
            "application/json",
            **bearer(learner),
        ).status_code
        == 204
    )
    assert get(path, learner).json()["progress"] is None


def test_mentoring_material_changes_reset_progress_without_sharing_it(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    mentor = therapist(sign_in, 1803)
    learner = sign_in(make_phone(1804))
    outsider = sign_in(make_phone(1805))
    app = Client()
    assert (
        app.put(
            "/api/therapist/mentoring",
            {"topics": ["case_study"]},
            "application/json",
            **bearer(mentor),
        ).status_code
        == 204
    )
    listed = get("/api/academic-mentors", learner).json()["items"][0]["id"]
    identity = post(LEARNER, learner, {"mentor_id": listed, "topic": "case_study"}).json()["id"]
    assert post(f"{MENTOR}/{identity}/reply", mentor, {"accepted": True}).status_code == 204
    start = timezone.now().replace(microsecond=0)
    MentorRequest.objects.filter(pk=identity).update(proposed_start=start, confirmed_at=start)
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=30))
    path = f"/api/mentoring-requests/{identity}/feedback"
    payload: dict[str, str | None] = {"next_step": "review_material", "material": "preregistration"}

    def publish(data: dict[str, str | None]) -> int:
        return app.put(path, data, "application/json", **bearer(mentor)).status_code

    assert publish(payload | {"material": "https://example.test"}) == 422
    assert publish(payload | {"material": "preregistration"}) == 204
    state = get(path, learner).json()
    assert state["material"] == "preregistration"
    assert get(path, outsider).status_code == 404
    assert (
        app.put(
            f"{path}/progress",
            {"revision": state["revision"], "progress": "started"},
            "application/json",
            **bearer(learner),
        ).status_code
        == 204
    )
    assert publish({"next_step": "review_material"}) == 204
    previous = get(path, learner).json()
    assert previous["material"] == "preregistration" and previous["progress"] == "started"
    assert publish(payload | {"material": "student-group"}) == 204
    updated = get(path, learner).json()
    assert updated["material"] == "student-group" and updated["progress"] is None
    assert updated["revision"] != previous["revision"]
    assert get(path, mentor).json()["progress"] is None
    assert publish(payload | {"material": None}) == 204
    assert "material" not in get(path, learner).json()
