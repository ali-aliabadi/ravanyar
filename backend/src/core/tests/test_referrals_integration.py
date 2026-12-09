from collections.abc import Callable
from datetime import timedelta
from io import StringIO
from uuid import UUID

import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from core import referrals
from core.access import (
    OPINION_SHARE_VERSION,
    REFERRAL_VERSION,
    SECOND_OPINION_QUESTION_VERSION,
    SECOND_OPINION_VERSION,
    WRITTEN_OPINION_VERSION,
)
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


def test_alternative_after_decline_requires_new_recipient_and_consent(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, previous, _, payload = referral_parties(sign_in, 952)
    replacement_phone = make_phone(955)
    replacement = sign_in(replacement_phone, role="therapist")
    specialist = Account.objects.get(phone_index=blind_index(replacement_phone))
    TherapistProfile.objects.create(
        account=specialist, display_name="متخصص جایگزین نمونه", status=Review.APPROVED
    )
    question = "پرسش آزمایشی اولیه"
    original = post(PATH, sender, payload | {"consultation_question": question}).json()["id"]
    prior = f"{PATH}/{original}"
    alternative = f"{prior}/alternative"
    choice = {"recipient_id": str(specialist.pk)}
    app = Client()
    assert get(prior, sender).json()["alternative_excluded_recipient"] is None
    assert post(alternative, sender, choice).status_code == 409
    assert (
        app.put(
            f"{prior}/consent", {"version": SECOND_OPINION_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    assert (
        app.put(f"{prior}/response", {"decision": "decline"}, JSON, **bearer(previous)).status_code
        == 204
    )
    assert get(prior, sender).json()["alternative_excluded_recipient"] == payload["recipient_id"]
    assert get(prior, owner).json()["alternative_excluded_recipient"] is None
    assert get(prior, previous).status_code == 404
    assert post(alternative, owner, choice).status_code == 403
    assert post(alternative, previous, choice).status_code == 404
    assert post(alternative, sender, {"recipient_id": payload["recipient_id"]}).status_code == 409
    proposed = post(alternative, sender, choice)
    assert proposed.status_code == 201 and proposed["Cache-Control"] == "no-store"
    assert post(alternative, sender, choice).status_code == 409
    new_path = f"{PATH}/{proposed.json()['id']}"
    assert get(new_path, replacement).status_code == 404
    preview = get(new_path, owner).json()
    assert preview["recipient"] == "متخصص جایگزین نمونه"
    assert preview["status"] == "proposed" and preview["summary"] == SUMMARY
    assert (
        preview["consultation_question"] is None and preview["consent_version"] == REFERRAL_VERSION
    )
    assert (
        app.put(
            f"{new_path}/consent", {"version": REFERRAL_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    assert get(new_path, replacement).json()["summary"] == SUMMARY
    assert get(prior, sender).json()["status"] == "declined"
    declined = get(f"{PATH}?status=declined", sender).json()["items"]
    assert [row["id"] for row in declined] == [original]
    assert Referral.objects.get(pk=original).question_ct is None


def test_case_list_is_limited_to_the_client_and_originating_therapist(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 960)
    phone = make_phone(963)
    other_specialist = sign_in(phone, role="therapist")
    account = Account.objects.get(phone_index=blind_index(phone))
    TherapistProfile.objects.create(
        account=account, display_name="پاسخ‌دهندهٔ دوم نمونه", status=Review.APPROVED
    )
    first = post(PATH, sender, payload).json()["id"]
    second = post(PATH, sender, payload | {"recipient_id": str(account.pk)}).json()["id"]
    other_sender, other_client, _, _, foreign = referral_parties(sign_in, 965)
    unrelated = post(PATH, other_sender, foreign).json()["id"]
    app = Client()
    assert (
        app.put(
            f"{PATH}/{first}/consent", {"version": REFERRAL_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    assert get(f"{PATH}/{first}", recipient).status_code == 200
    assert get(f"{PATH}/{second}", other_specialist).status_code == 404
    case = f"{PATH}/{first}/case"
    for party in (owner, sender):
        response = get(case, party)
        assert response.status_code == 200 and response["Cache-Control"] == "no-store"
        items = {item["id"]: item for item in response.json()["items"]}
        assert set(items) == {first, second} and unrelated not in items
        assert items[first]["status"] == "shared" and items[second]["status"] == "proposed"
        for item in items.values():
            assert "summary" not in item and "consultation_question" not in item
    for party in (recipient, other_specialist, other_client, other_sender):
        assert get(case, party).status_code == 404
    assert get(f"{PATH}?status=unknown", owner).status_code == 422
    assert get(f"{PATH}?status=proposed", other_specialist).json()["items"] == []
    waiting = get(f"{case}?status=shared", owner).json()["items"]
    assert [row["id"] for row in waiting] == [first]
    assert (
        app.put(
            f"{PATH}/{first}/response", {"decision": "accept"}, JSON, **bearer(recipient)
        ).status_code
        == 204
    )
    assert get(f"{PATH}?status=shared", owner).json()["items"] == []
    accepted = get(f"{PATH}?status=accepted", owner).json()["items"]
    assert [row["id"] for row in accepted] == [first]
    sent = get(f"{PATH}?direction=sent&status=accepted", sender).json()["items"]
    assert [row["id"] for row in sent] == [first]
    received = get(f"{PATH}?direction=received&status=accepted", recipient).json()["items"]
    assert [row["id"] for row in received] == [first]
    assert get(f"{PATH}?direction=sent", recipient).json()["items"] == []
    assert get(f"{PATH}?direction=received", other_specialist).json()["items"] == []
    assert get(f"{PATH}?direction=received", owner).status_code == 403
    assert get(f"{PATH}?direction=other", sender).status_code == 422
    Referral.objects.filter(pk=second).update(expires_at=timezone.now() - timedelta(minutes=1))
    closed = get(f"{case}?status=closed", owner).json()["items"]
    assert [(row["id"], row["status"]) for row in closed] == [(second, "closed")]
    assert get(f"{PATH}?status=closed", other_specialist).json()["items"] == []
    origin = Referral.objects.values_list("booking__slot__therapist_id", flat=True).get(pk=first)
    TherapistProfile.objects.filter(pk=origin).update(status=Review.REJECTED)
    assert get(case, sender).status_code == 404
    assert get(case, owner).status_code == 200


def test_second_opinion_question_requires_its_own_consent_version(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 717)
    question = "در این سناریوی ساختگی چه ارزیابی بیشتری مفید است؟"
    assert post(PATH, sender, payload | {"consultation_question": "  "}).status_code == 422
    proposed = post(PATH, sender, payload | {"consultation_question": question})
    assert proposed.status_code == 201
    identity = proposed.json()["id"]
    endpoint = f"{PATH}/{identity}"
    receipt = f"{endpoint}/consent"
    sealed = Referral.objects.get(pk=identity).question_ct
    assert sealed is not None and question.encode() not in bytes(sealed)
    assert get(endpoint, recipient).status_code == 404
    assert get(endpoint, sender).json()["consultation_question"] is None
    preview = get(endpoint, owner).json()
    assert preview["consultation_question"] == question
    assert preview["summary"] == SUMMARY
    assert preview["consent_version"] == SECOND_OPINION_VERSION
    app = Client()
    assert app.put(receipt, {"version": REFERRAL_VERSION}, JSON, **bearer(owner)).status_code == 422
    assert get(endpoint, recipient).status_code == 404
    assert (
        app.put(receipt, {"version": SECOND_OPINION_VERSION}, JSON, **bearer(owner)).status_code
        == 204
    )
    assert "consultation_question" not in get(PATH, recipient).json()["items"][0]
    assert get(endpoint, recipient).json()["consultation_question"] == question
    assert app.delete(receipt, **bearer(owner)).status_code == 204
    assert Referral.objects.get(pk=identity).question_ct is None
    assert get(endpoint, recipient).status_code == 404


def test_written_opinion_requires_separate_consent_and_stays_with_client(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 788)
    question = "چه اطلاعات بیشتری برای بررسی نمونه لازم است؟"
    response = {"text": "پاسخ تخصصی ساختگی برای آزمون دسترسی"}
    identity = post(PATH, sender, payload | {"consultation_question": question}).json()["id"]
    endpoint = f"{PATH}/{identity}"
    opinion = f"{endpoint}/written-opinion"
    consent = f"{opinion}/consent"
    grant = {"version": WRITTEN_OPINION_VERSION}
    app = Client()
    assert get(opinion, owner).status_code == 404
    assert (
        app.put(
            f"{endpoint}/consent", {"version": SECOND_OPINION_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    assert (
        app.put(
            f"{endpoint}/response", {"decision": "accept"}, JSON, **bearer(recipient)
        ).status_code
        == 204
    )
    assert post(opinion, recipient, response).status_code == 409
    assert get(opinion, sender).status_code == 404
    assert (
        app.put(consent, {"version": SECOND_OPINION_VERSION}, JSON, **bearer(owner)).status_code
        == 422
    )
    assert app.put(consent, grant, JSON, **bearer(recipient)).status_code == 403
    assert app.put(consent, grant, JSON, **bearer(owner)).status_code == 204
    assert get(opinion, recipient).json()["can_publish"] is True
    assert post(opinion, owner, response).status_code == 403
    assert post(opinion, recipient, response).status_code == 204
    assert post(opinion, recipient, response).status_code == 409
    stored = Referral.objects.get(pk=identity)
    assert stored.opinion_ct and response["text"].encode() not in bytes(stored.opinion_ct)
    opened = get(opinion, owner)
    assert opened["Cache-Control"] == "no-store" and opened.json()["text"] == response["text"]
    assert get(opinion, recipient).json()["text"] is None
    assert get(opinion, sender).status_code == 404
    assert AccessLog.objects.filter(
        actor=stored.booking.client, purpose=Purpose.WRITTEN_OPINION
    ).exists()
    share = f"{opinion}/share"
    share_grant = {"version": OPINION_SHARE_VERSION}
    assert app.put(share, grant, JSON, **bearer(owner)).status_code == 422
    assert app.put(share, share_grant, JSON, **bearer(recipient)).status_code == 403
    assert app.put(share, share_grant, JSON, **bearer(owner)).status_code == 204
    assert get(endpoint, sender).json()["written_opinion_shared"] is True
    assert get(opinion, sender).json()["text"] == response["text"]
    assert get(opinion, recipient).json()["text"] is None
    assert AccessLog.objects.filter(
        actor=stored.booking.slot.therapist, purpose=Purpose.WRITTEN_OPINION
    ).exists()
    assert app.delete(share, **bearer(owner)).status_code == 204
    assert get(opinion, sender).status_code == 404
    assert get(opinion, owner).json()["text"] == response["text"]
    assert app.put(share, share_grant, JSON, **bearer(owner)).status_code == 204
    assert app.delete(consent, **bearer(owner)).status_code == 204
    stored.refresh_from_db()
    assert stored.opinion_ct is None and stored.opinion_consent_at is None
    assert stored.opinion_shared_at is None and get(opinion, sender).status_code == 404
    assert get(endpoint, recipient).json()["consultation_question"] == question
    assert app.put(consent, grant, JSON, **bearer(owner)).status_code == 204
    assert post(opinion, recipient, response).status_code == 204
    Referral.objects.filter(pk=identity).update(expires_at=timezone.now() - timedelta(minutes=1))
    assert get(opinion, owner).status_code == 404
    referrals.expire()
    assert Referral.objects.get(pk=identity).opinion_ct is None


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


def test_recipient_decisions_keep_consent_boundaries(sign_in: Callable[..., str]) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 588)
    identity = post(PATH, sender, payload).json()["id"]
    endpoint = f"{PATH}/{identity}"
    action = f"{endpoint}/response"
    app = Client()
    assert app.put(action, {"decision": "accept"}, JSON, **bearer(recipient)).status_code == 404
    approved = app.put(f"{endpoint}/consent", {"version": REFERRAL_VERSION}, JSON, **bearer(owner))
    assert approved.status_code == 204
    assert app.put(action, {"decision": "accept"}, JSON, **bearer(owner)).status_code == 403
    assert app.put(action, {"decision": "accept"}, JSON, **bearer(sender)).status_code == 404
    before = Referral.objects.get(pk=identity)
    for _ in range(2):
        result = app.put(action, {"decision": "accept"}, JSON, **bearer(recipient))
        assert result.status_code == 204 and result["Cache-Control"] == "no-store"
    after = Referral.objects.get(pk=identity)
    assert after.accepted_at is not None and after.expires_at == before.expires_at
    assert get(endpoint, sender).json()["accepted_at"] is not None
    assert get(endpoint, owner).json()["status"] == "shared"
    assert get(endpoint, recipient).json()["summary"] == SUMMARY
    assert app.put(action, {"decision": "decline"}, JSON, **bearer(recipient)).status_code == 204
    assert get(endpoint, recipient).status_code == 404
    assert get(PATH, recipient).json()["items"] == []
    assert get(endpoint, owner).json()["status"] == "declined"
    assert get(endpoint, sender).json()["summary"] is None
    stored = Referral.objects.get(pk=identity)
    assert stored.snapshot_ct is None and stored.closed_at is not None
    assert stored.version == REFERRAL_VERSION
    assert post(PATH, sender, payload).status_code == 201


def test_recipient_can_finish_a_review_without_altering_consent(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 1310)
    identity = post(PATH, sender, payload).json()["id"]
    endpoint = f"{PATH}/{identity}"
    action = f"{endpoint}/response"
    consent = f"{endpoint}/consent"
    app = Client()
    completed = {"decision": "complete"}
    assert app.put(action, completed, JSON, **bearer(recipient)).status_code == 404
    assert app.put(consent, {"version": REFERRAL_VERSION}, JSON, **bearer(owner)).status_code == 204
    assert app.put(action, completed, JSON, **bearer(recipient)).status_code == 409
    assert app.put(action, completed, JSON, **bearer(sender)).status_code == 404
    assert app.put(action, completed, JSON, **bearer(owner)).status_code == 403
    assert app.put(action, {"decision": "accept"}, JSON, **bearer(recipient)).status_code == 204
    before = get(endpoint, recipient).json()
    assert app.put(action, completed, JSON, **bearer(recipient)).status_code == 204
    after = get(endpoint, recipient).json()
    assert after["review_completed_at"] is not None
    assert after["status"] == "shared" and after["summary"] == before["summary"]
    assert after["expires_at"] == before["expires_at"]
    assert app.put(action, completed, JSON, **bearer(recipient)).status_code == 204
    for party in (owner, sender):
        visible = get(f"{PATH}?status=reviewed", party).json()["items"]
        assert [entry["id"] for entry in visible] == [identity]
        assert visible[0]["review_completed_at"] == after["review_completed_at"]
    assert app.put(action, {"decision": "decline"}, JSON, **bearer(recipient)).status_code == 409
    assert app.delete(consent, **bearer(owner)).status_code == 204
    assert get(endpoint, recipient).status_code == 404
    assert get(endpoint, owner).json()["review_completed_at"] == after["review_completed_at"]
    assert Referral.objects.get(pk=identity).snapshot_ct is None


def test_referral_access_term_is_fixed_by_the_first_approval(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 913)
    identity = post(PATH, sender, payload).json()["id"]
    endpoint = f"{PATH}/{identity}"
    consent = f"{endpoint}/consent"
    choice = {"version": REFERRAL_VERSION, "days": 3}
    app = Client()
    for invalid in (0, 15, True):
        assert (
            app.put(consent, choice | {"days": invalid}, JSON, **bearer(owner)).status_code == 422
        )
    assert app.put(consent, choice, JSON, **bearer(owner)).status_code == 204
    approved = Referral.objects.get(pk=identity)
    assert approved.shared_at is not None
    assert approved.expires_at == approved.shared_at + timedelta(days=3)
    assert get(endpoint, recipient).json()["summary"] == SUMMARY
    assert app.put(consent, {"version": REFERRAL_VERSION}, JSON, **bearer(owner)).status_code == 204
    assert Referral.objects.get(pk=identity).expires_at == approved.expires_at
    monkeypatch.setattr(timezone, "now", lambda: approved.expires_at)
    assert get(endpoint, recipient).status_code == 404
    referrals.expire()
    assert Referral.objects.get(pk=identity).snapshot_ct is None


def test_second_opinion_can_share_only_the_question_and_still_receive_a_reply(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, original_note, payload = referral_parties(sign_in, 945)
    question = "برای مثال ساختگی چه منبع آموزشی پیشنهاد می‌کنید؟"
    app = Client()
    narrow = {"version": SECOND_OPINION_QUESTION_VERSION, "days": 3}
    general = post(PATH, sender, payload).json()["id"]
    routine = f"{PATH}/{general}/consent"
    assert app.put(routine, narrow, JSON, **bearer(owner)).status_code == 422
    assert app.delete(routine, **bearer(owner)).status_code == 204
    identity = post(PATH, sender, payload | {"consultation_question": question}).json()["id"]
    path = f"{PATH}/{identity}"
    consent = f"{path}/consent"
    preview = get(path, owner).json()
    assert preview["question_only_version"] == narrow["version"] and preview["summary"] == SUMMARY
    assert get(path, recipient).status_code == 404
    assert app.put(consent, narrow, JSON, **bearer(owner)).status_code == 204
    assert app.put(consent, narrow, JSON, **bearer(owner)).status_code == 204
    assert (
        app.put(consent, {"version": SECOND_OPINION_VERSION}, JSON, **bearer(owner)).status_code
        == 422
    )
    stored = Referral.objects.get(pk=identity)
    assert stored.snapshot_ct is None and stored.question_ct is not None
    shared = get(path, recipient)
    assert shared["Cache-Control"] == "no-store"
    assert shared.json()["summary"] is None and shared.json()["consultation_question"] == question
    assert get(original_note, owner).json()["summary"] == SUMMARY
    assert (
        app.put(f"{path}/response", {"decision": "accept"}, JSON, **bearer(recipient)).status_code
        == 204
    )
    opinion = f"{path}/written-opinion"
    assert (
        app.put(
            f"{opinion}/consent", {"version": WRITTEN_OPINION_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    reply = {"text": "نظر نوشتاری ساختگی"}
    assert post(opinion, recipient, reply).status_code == 204
    assert get(opinion, owner).json()["text"] == reply["text"]
    assert (
        app.put(
            f"{opinion}/share", {"version": OPINION_SHARE_VERSION}, JSON, **bearer(owner)
        ).status_code
        == 204
    )
    assert get(opinion, sender).json()["text"] == reply["text"]
    assert app.delete(consent, **bearer(owner)).status_code == 204
    assert get(path, recipient).status_code == 404
    assert get(opinion, sender).status_code == 404


def test_client_goals_share_is_separate_and_bound_to_the_preview(
    sign_in: Callable[..., str],
) -> None:
    sender, owner, recipient, _, payload = referral_parties(sign_in, 1730)
    stranger = sign_in(make_phone(1733))
    identity = post(PATH, sender, payload).json()["id"]
    referral = f"{PATH}/{identity}"
    goals = f"{referral}/goals"
    profile = "/api/me/record/profile"
    app = Client()
    record = {
        "goals": "Synthetic goal",
        "background": "Private background",
        "medications": "Private",
    }

    def update(path: str, token: str, body: dict[str, str]) -> int:
        return app.put(path, body, JSON, **bearer(token)).status_code

    assert update(profile, owner, record) == 204
    assert get(goals, owner).status_code == 409
    assert get(goals, recipient).status_code == 404
    assert update(f"{referral}/consent", owner, {"version": REFERRAL_VERSION}) == 204
    preview_response = get(goals, owner)
    assert preview_response["Cache-Control"] == "no-store"
    preview = preview_response.json()
    assert preview["preview"] == record["goals"] and preview["shared"] is None
    assert get(goals, recipient).json()["shared"] is None
    assert get(goals, sender).status_code == 404
    assert get(goals, stranger).status_code == 404

    approval = {"version": preview["version"], "revision": preview["revision"]}
    assert update(goals, recipient, approval) == 403
    assert update(profile, owner, record | {"goals": "Revised synthetic goal"}) == 204
    assert update(goals, owner, approval) == 422
    approval["revision"] = get(goals, owner).json()["revision"]
    assert update(goals, owner, approval) == 204
    shared = get(goals, recipient)
    assert shared["Cache-Control"] == "no-store"
    assert shared.json()["shared"] == "Revised synthetic goal"
    assert shared.json()["preview"] is None and shared.json()["revision"] is None
    assert "Private" not in shared.content.decode()
    stored = Referral.objects.get(pk=identity)
    assert stored.goals_snapshot_ct is not None
    assert b"Revised synthetic goal" not in bytes(stored.goals_snapshot_ct)
    assert stored.goals_shared_at is not None and stored.goals_share_version == approval["version"]

    assert update(profile, owner, record) == 204
    assert get(goals, recipient).json()["shared"] == "Revised synthetic goal"
    assert app.delete(goals, **bearer(owner)).status_code == 204
    assert get(goals, recipient).json()["shared"] is None
    assert get(referral, recipient).json()["summary"] == SUMMARY
    approval["revision"] = get(goals, owner).json()["revision"]
    assert update(goals, owner, approval) == 204
    assert app.delete(f"{referral}/consent", **bearer(owner)).status_code == 204
    assert get(goals, recipient).status_code == 404
    assert Referral.objects.get(pk=identity).goals_snapshot_ct is None
