from collections.abc import Callable
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import Account, WorkplaceFeedbackReceipt, WorkplaceProgram
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post
from core.workplace_feedback import tally

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ADMIN = "/api/admin/workplace-programs"
REDEEM = "/api/workplace-programs/open"


def test_workplace_program_codes_are_blinded_and_revocable(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(710))
    Account.objects.filter(phone_index=blind_index(make_phone(710))).update(role="admin")
    learner = sign_in(make_phone(711))
    another = sign_in(make_phone(712))
    details = {"title": "برنامهٔ آموزشی سازمان نمونه", "overview": "شرح آموزشی ساختگی"}
    assert get(ADMIN, learner).status_code == 403
    assert post(ADMIN, learner, details).status_code == 403
    created = post(ADMIN, admin, details)
    assert created.status_code == 201
    assert created["Cache-Control"] == "no-store"
    record = created.json()
    code = record["code"]
    assert len(code) == 32
    program = WorkplaceProgram.objects.get(pk=record["id"])
    assert program.invite_index != code
    index = get(ADMIN, admin).json()["items"][0]
    assert "code" not in index and "invite_index" not in index
    assert Client().post(REDEEM, {"code": code}, "application/json").status_code == 401
    assert post(REDEEM, admin, {"code": code}).status_code == 403
    assert post(REDEEM, learner, {"code": "x" * 32}).status_code == 404
    response = post(REDEEM, learner, {"code": code})
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response.json() == details
    assert post(REDEEM, another, {"code": code}).json() == details
    assert get(ADMIN, admin).json()["items"][0] == index
    revoke = f"{ADMIN}/{record['id']}/invite"
    assert Client().delete(revoke, **bearer(learner)).status_code == 403
    assert Client().delete(revoke, **bearer(admin)).status_code == 204
    assert post(REDEEM, learner, {"code": code}).status_code == 404


def test_workplace_invitation_ends_after_its_final_tehran_day(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin_phone = make_phone(1320)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(1321))
    now = timezone.now()
    today = now.astimezone(ZoneInfo("Asia/Tehran")).date()
    details = {
        "title": "برنامهٔ نمونه",
        "overview": "معرفی ساختگی",
        "collect_feedback": True,
        "collect_needs": True,
    }
    past = details | {"invite_ends_on": (today - timedelta(days=1)).isoformat()}
    assert post(ADMIN, admin, past).status_code == 422
    issued = post(ADMIN, admin, details | {"invite_ends_on": today.isoformat()})
    assert issued.status_code == 201
    invitation = {"code": issued.json()["code"]}
    base = f"{ADMIN}/{issued.json()['id']}"
    start = now + timedelta(days=2)
    activity = {
        "title": "کارگاه نمونه",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
    }
    assert post(f"{base}/schedule", admin, activity).status_code == 201
    program = post(REDEEM, learner, invitation).json()
    assert program["invite_ends_on"] == today.isoformat()
    assert get(ADMIN, admin).json()["items"][0]["invite_ends_on"] == today.isoformat()
    calendar = "/api/workplace-programs/calendar"
    assert post(calendar, learner, invitation).status_code == 200

    monkeypatch.setattr(timezone, "now", lambda: now + timedelta(days=1))
    assert post(REDEEM, learner, invitation).status_code == 404
    assert post(calendar, learner, invitation).status_code == 404
    assert (
        post(
            "/api/workplace-programs/feedback",
            learner,
            invitation
            | {
                "version": program["feedback_version"],
                "helpful": True,
            },
        ).status_code
        == 404
    )
    assert (
        post(
            "/api/workplace-programs/needs",
            learner,
            invitation
            | {
                "version": program["needs_version"],
                "topic": "workload",
            },
        ).status_code
        == 404
    )
    assert get(f"{base}/feedback-report", admin).status_code == 409
    assert Client().delete(f"{base}/invite", **bearer(admin)).status_code == 204
    assert get(f"{base}/feedback-report", admin).json() == {"band": "suppressed"}


def test_workplace_schedule_uses_the_existing_invitation(
    sign_in: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    admin_phone = make_phone(870)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(871))
    details = {"title": "برنامهٔ آزمایشی", "overview": "معرفی ساختگی"}
    created = post(ADMIN, admin, details).json()
    path = f"{ADMIN}/{created['id']}/schedule"
    invite = {"code": created["code"]}
    now = timezone.now()
    start = now + timedelta(days=1)
    entry = {
        "title": "کارگاه گروهی آزمایشی",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=2)).isoformat(),
    }
    assert post(path, learner, entry).status_code == 403
    assert get(path, learner).status_code == 403
    assert post(path, admin, entry | {"end_at": entry["start_at"]}).status_code == 422
    assert post(REDEEM, learner, invite).json() == details
    later = post(
        path,
        admin,
        entry | {"title": "نشست بعد", "start_at": (start + timedelta(hours=1)).isoformat()},
    ).json()["id"]
    earlier = post(path, admin, entry)
    assert earlier.status_code == 201
    schedule = post(REDEEM, learner, invite).json()["schedule"]
    assert [item["title"] for item in schedule] == [entry["title"], "نشست بعد"]
    assert "id" not in schedule[0]
    assert post(REDEEM, learner, {"code": "x" * 32}).status_code == 404
    assert Client().delete(f"{path}/{later}", **bearer(admin)).status_code == 204
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(minutes=30))
    assert len(post(REDEEM, learner, invite).json()["schedule"]) == 1
    monkeypatch.setattr(timezone, "now", lambda: start + timedelta(hours=2))
    assert post(REDEEM, learner, invite).json() == details
    revoke = f"{ADMIN}/{created['id']}/invite"
    assert Client().delete(revoke, **bearer(admin)).status_code == 204
    assert post(REDEEM, learner, invite).status_code == 404


def test_private_consultation_entry_is_optional_and_only_in_valid_programmes(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(872)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(873))
    details = {"title": "برنامهٔ آزمایشی", "overview": "معرفی ساختگی"}
    enabled = details | {"offers_private_consultation": True}
    assert post(ADMIN, learner, enabled).status_code == 403
    assert post(ADMIN, admin, details | {"offers_private_consultation": "true"}).status_code == 422
    issued = post(ADMIN, admin, enabled).json()
    plain = post(ADMIN, admin, details).json()
    items = {item["id"]: item for item in get(ADMIN, admin).json()["items"]}
    assert items[issued["id"]]["offers_private_consultation"] is True
    assert items[plain["id"]]["offers_private_consultation"] is False
    invite = {"code": issued["code"]}
    assert post(REDEEM, learner, invite).json() == enabled
    assert post(REDEEM, learner, {"code": plain["code"]}).json() == details
    assert not WorkplaceFeedbackReceipt.objects.exists()
    assert Client().delete(f"{ADMIN}/{issued['id']}/invite", **bearer(admin)).status_code == 204
    assert post(REDEEM, learner, invite).status_code == 404


def test_workplace_calendar_has_private_stable_events_and_requires_valid_invite(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(874)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner, other = (sign_in(make_phone(number)) for number in (875, 876))
    issued = post(ADMIN, admin, {"title": "نام سازمان ساختگی", "overview": "شرح برنامه"}).json()
    schedule = f"{ADMIN}/{issued['id']}/schedule"
    path = "/api/workplace-programs/calendar"
    invitation = {"code": issued["code"]}
    assert post(path, admin, invitation).status_code == 403
    assert post(path, learner, invitation).status_code == 409
    assert post(path, learner, {"code": "x" * 32}).status_code == 404
    now = timezone.now()
    for day in (1, 2):
        start = now + timedelta(days=day)
        payload = {
            "title": "نشست داخلی",
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=2)).isoformat(),
        }
        assert post(schedule, admin, payload).status_code == 201

    response = post(path, learner, invitation)
    assert response.status_code == 200 and response["Content-Type"].startswith("text/calendar")
    assert response["Cache-Control"] == "no-store"
    assert response["Content-Disposition"] == 'attachment; filename="program.ics"'
    file = response.content.decode()
    assert file.count("BEGIN:VEVENT") == 2
    assert file.count("TRIGGER:-PT30M") == 2
    assert file.count("SUMMARY:Scheduled activity") == 2
    assert "نشست داخلی" not in file and "نام سازمان ساختگی" not in file
    assert issued["code"] not in file

    def uids(content: bytes) -> list[str]:
        return [line for line in content.decode().splitlines() if line.startswith("UID:")]

    assert uids(response.content) == uids(post(path, learner, invitation).content)
    assert not set(uids(response.content)) & set(uids(post(path, other, invitation).content))
    assert Client().delete(f"{ADMIN}/{issued['id']}/invite", **bearer(admin)).status_code == 204
    assert post(path, learner, invitation).status_code == 404


def test_workplace_feedback_keeps_only_a_sealed_tally_and_opaque_receipts(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(879)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner, other = (sign_in(make_phone(number)) for number in (880, 881))
    details = {"title": "آموزش ساختگی", "overview": "معرفی نمونه"}
    made = post(ADMIN, admin, details | {"collect_feedback": True}).json()
    ordinary = post(ADMIN, admin, details).json()
    path = "/api/workplace-programs/feedback"
    code = {"code": made["code"]}
    opened = post(REDEEM, learner, code).json()
    assert opened["feedback_submitted"] is False
    version = opened["feedback_version"]
    vote = code | {"version": version, "helpful": True}
    assert post(path, admin, vote).status_code == 403
    assert post(path, learner, vote | {"version": "obsolete"}).status_code == 422
    assert post(path, learner, vote | {"code": "x" * 32}).status_code == 404
    assert post(path, learner, vote | {"code": ordinary["code"]}).status_code == 409
    row = WorkplaceProgram.objects.get(pk=made["id"])
    assert tally(row) == (0, 0)
    assert post(path, learner, vote).status_code == 204
    assert post(path, learner, vote | {"helpful": False}).status_code == 204
    assert post(REDEEM, learner, code).json()["feedback_submitted"] is True
    assert post(REDEEM, other, code).json()["feedback_submitted"] is False
    assert post(path, other, vote | {"helpful": False}).status_code == 204
    row.refresh_from_db()
    assert tally(row) == (1, 1)

    assert set(WorkplaceFeedbackReceipt.objects.values().first() or {}) == {
        "id",
        "program_id",
        "receipt_index",
    }
    assert WorkplaceFeedbackReceipt.objects.filter(program=row).count() == 2
    assert set(post(REDEEM, other, code).json()) == {
        "title",
        "overview",
        "feedback_submitted",
        "feedback_version",
    }
    revoke = f"{ADMIN}/{made['id']}/invite"
    assert Client().delete(revoke, **bearer(admin)).status_code == 204
    assert post(path, learner, vote).status_code == 404
    assert not WorkplaceFeedbackReceipt.objects.filter(program=row).exists()
    assert tally(row) == (1, 1)


def test_only_closed_programs_with_enough_responses_in_each_group_have_a_report(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(883)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    clients = [sign_in(make_phone(number)) for number in range(884, 897)]
    draft = {"title": "آموزش نمونه", "overview": "معرفی ساختگی", "collect_feedback": True}
    eligible = post(ADMIN, admin, draft).json()
    small_cell = post(ADMIN, admin, draft).json()
    feedback = "/api/workplace-programs/feedback"
    for program, yes in ((eligible, 8), (small_cell, 10)):
        code = {"code": program["code"]}
        overview = post(REDEEM, clients[0], code).json()
        for index, token in enumerate(clients):
            vote = code | {"version": overview["feedback_version"], "helpful": index < yes}
            assert post(feedback, token, vote).status_code == 204
        path = f"{ADMIN}/{program['id']}/feedback-report"
        assert get(path, clients[0]).status_code == 403
        assert get(path, admin).status_code == 409
        assert (
            Client().delete(f"{ADMIN}/{program['id']}/invite", **bearer(admin)).status_code == 204
        )
        result = get(path, admin)
        assert result.status_code == 200 and result["Cache-Control"] == "no-store"
        expected = "mostly_helpful" if program == eligible else "suppressed"
        assert result.json() == {"band": expected}
        assert get(path, admin).json() == result.json()


def test_workplace_needs_vote_is_invited_optional_and_one_time(
    sign_in: Callable[..., str],
) -> None:
    from core import workplace_needs

    admin_phone = make_phone(1126)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    client = sign_in(make_phone(1127))
    another = sign_in(make_phone(1128))
    body = {"title": "Synthetic programme", "overview": "Educational overview"}
    invite = post(ADMIN, admin, body | {"collect_needs": True, "collect_feedback": True}).json()
    plain = post(ADMIN, admin, body).json()
    endpoint = "/api/workplace-programs/needs"
    data = {"code": invite["code"], "version": workplace_needs.VERSION, "topic": "communication"}
    assert post(endpoint, admin, data).status_code == 403
    assert post(endpoint, client, data | {"code": "x" * 32}).status_code == 404
    assert post(endpoint, client, data | {"code": plain["code"]}).status_code == 409
    assert post(endpoint, client, data | {"version": "old"}).status_code == 422
    assert post(endpoint, client, data | {"topic": "other"}).status_code == 422
    opened = post(REDEEM, client, {"code": invite["code"]}).json()
    assert opened["needs_version"] == workplace_needs.VERSION and not opened["needs_submitted"]
    assert post(endpoint, client, data).status_code == 204
    assert post(endpoint, client, data | {"topic": "workload"}).status_code == 204
    assert post(endpoint, another, data | {"topic": "workload"}).status_code == 204
    opened = post(REDEEM, client, {"code": invite["code"]}).json()
    assert opened["needs_submitted"] and not opened["feedback_submitted"]
    assert "topic" not in opened and "tally" not in opened
    program = WorkplaceProgram.objects.get(pk=invite["id"])
    assert workplace_needs.tally(program) == {"communication": 1, "workload": 1, "teamwork": 0}
    assert program.needs_tally_ct is not None
    assert b"communication" not in bytes(program.needs_tally_ct)
    assert Client().delete(f"{ADMIN}/{program.pk}/invite", **bearer(admin)).status_code == 204
    assert post(endpoint, client, data).status_code == 404
    assert not WorkplaceFeedbackReceipt.objects.filter(program=program).exists()


def test_workplace_needs_report_requires_closed_survey_and_safe_topic_groups(
    sign_in: Callable[..., str],
) -> None:
    from core import workplace_needs

    admin_phone = make_phone(1130)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    numbers = {
        topic: (6 if topic == workplace_needs.Topic.TEAMWORK else 5)
        for topic in workplace_needs.Topic
    }
    phones = iter(range(1131, 1147))
    voters = {
        topic: [sign_in(make_phone(next(phones))) for _ in range(size)]
        for topic, size in numbers.items()
    }
    first = voters[workplace_needs.Topic.COMMUNICATION][0]
    for name, group_size in (("suppressed", 4), ("tied", 5), ("leading", 6)):
        body = {"title": f"Synthetic {name} programme", "overview": "Training overview"}
        invite = post(ADMIN, admin, body | {"collect_needs": True}).json()
        path = f"{ADMIN}/{invite['id']}"
        assert get(f"{path}/needs-report", first).status_code == 403
        assert get(f"{path}/needs-report", admin).status_code == 409
        for topic, people in voters.items():
            size = group_size if topic == workplace_needs.Topic.TEAMWORK else 5
            for learner in people[:size]:
                data = {"code": invite["code"], "version": workplace_needs.VERSION, "topic": topic}
                assert post("/api/workplace-programs/needs", learner, data).status_code == 204
        assert Client().delete(f"{path}/invite", **bearer(admin)).status_code == 204
        report = get(f"{path}/needs-report", admin)
        assert report["Cache-Control"] == "no-store"
        assert report.json() == {"result": name, "topic": "teamwork" if name == "leading" else None}
    plain = post(ADMIN, admin, {"title": "Synthetic", "overview": "Education"}).json()["id"]
    assert get(f"{ADMIN}/{plain}/needs-report", admin).status_code == 404
