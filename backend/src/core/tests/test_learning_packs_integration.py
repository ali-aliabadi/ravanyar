from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from core import learning_pack_feedback, learning_packs
from core.crypto import blind_index
from core.models import (
    Account,
    LearningPackAccess,
    LearningPackEdition,
    LearningPackFeedbackReceipt,
    Role,
)
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ADMIN = "/api/admin/learning-packs"
CATALOG = "/api/learning-packs"
RIGHTS = {"rights_basis": "original"}


def test_learning_pack_publication_preserves_editor_boundary(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(642))
    Account.objects.filter(phone_index=blind_index(make_phone(642))).update(role="admin")
    client = sign_in(make_phone(643))
    pack = {
        **RIGHTS,
        "title": "بستهٔ نمونه",
        "description": "معرفی نمونه",
        "instructor": "گروه آموزش نمونه",
        "outline": "تمرین اول\nتمرین دوم",
        "lesson_text": "متن پیش‌نویس درس",
    }
    assert Client().get(CATALOG).status_code == 401
    assert post(ADMIN, client, pack).status_code == 403
    assert post(ADMIN, admin, pack | {"lesson_text": "   "}).status_code == 422
    created = post(ADMIN, admin, pack)
    assert created.status_code == 201
    identity = created.json()["id"]
    item = f"{ADMIN}/{identity}"
    publish = f"{item}/publish"
    assert get(CATALOG, client).json()["items"] == []
    assert get(item, client).status_code == 403
    assert get(ADMIN, client).status_code == 403
    editorial = get(item, admin)
    assert editorial["Cache-Control"] == "no-store"
    assert editorial.json()["lesson_text"] == pack["lesson_text"]
    assert "lesson_text" not in get(ADMIN, admin).json()["items"][0]
    assert post(publish, client).status_code == 403
    assert post(publish, admin).status_code == 204
    (summary,) = get(CATALOG, client).json()["items"]
    assert summary["instructor"] == pack["instructor"]
    assert summary["outline"] == pack["outline"]
    assert summary["published_at"]
    assert "lesson_text" not in summary
    assert get(item, client).status_code == 403
    app = Client()
    changed = pack | {"title": "نام بازبینی‌شده"}
    assert app.put(item, changed, "application/json", **bearer(admin)).status_code == 409
    assert app.delete(publish, **bearer(client)).status_code == 403
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert get(CATALOG, client).json()["items"] == []
    assert app.put(item, changed, "application/json", **bearer(admin)).status_code == 204
    assert post(publish, admin).status_code == 204
    assert get(CATALOG, client).json()["items"][0]["title"] == changed["title"]


def test_free_learning_pack_access_is_account_bound(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(644))
    Account.objects.filter(phone_index=blind_index(make_phone(644))).update(role="admin")
    learner = sign_in(make_phone(645))
    other = sign_in(make_phone(646))
    fields = {
        **RIGHTS,
        "title": "آموزش ساختگی",
        "description": "معرفی نمونه",
        "instructor": "مدرس نمونه",
        "outline": "تمرین اول",
        "lesson_text": "متن کامل تمرین نمونه",
        "worksheet_text": "جای پاسخ برای تمرین ساختگی",
    }
    preview = post(ADMIN, admin, fields).json()["id"]
    assert post(f"{ADMIN}/{preview}/publish", admin).status_code == 204
    assert post(f"{CATALOG}/{preview}/access", learner).status_code == 404

    identity = post(ADMIN, admin, fields | {"free_access": True}).json()["id"]
    publish = f"{ADMIN}/{identity}/publish"
    access = f"{CATALOG}/{identity}/access"
    app = Client()
    assert app.get(access).status_code == 401
    assert post(access, learner).status_code == 404
    assert post(publish, admin).status_code == 204
    assert "worksheet_text" not in get(access, learner).json()
    for _ in range(2):
        assert post(access, learner).status_code == 204
    grant = LearningPackAccess.objects.get()
    assert grant.pack_index != identity
    item = get(access, learner)
    assert item["Cache-Control"] == "no-store"
    assert item.json()["lesson_text"] == fields["lesson_text"]
    assert item.json()["worksheet_text"] == fields["worksheet_text"]
    assert "worksheet_text" not in get(access, other).json()
    assert app.delete(access, **bearer(other)).status_code == 204
    assert LearningPackAccess.objects.filter(pk=grant.pk).exists()
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert get(access, learner).status_code == 404
    assert post(publish, admin).status_code == 204
    assert app.delete(access, **bearer(learner)).status_code == 204
    assert "worksheet_text" not in get(access, learner).json()
    assert post(access, learner).status_code == 204
    assert app.delete("/api/me", **bearer(learner)).status_code == 204
    assert not LearningPackAccess.objects.exists()
    assert get(access, learner).status_code == 401


def test_learning_pack_editions_follow_publication_transitions(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(747))
    Account.objects.filter(phone_index=blind_index(make_phone(747))).update(role="admin")
    client = sign_in(make_phone(748))
    content = {
        **RIGHTS,
        "title": "بستهٔ ساختگی",
        "description": "توضیح نمونه",
        "instructor": "مدرس نمونه",
        "outline": "تمرین نمونه",
        "lesson_text": "متن تمرین خصوصی",
    }
    identity = post(ADMIN, admin, content).json()["id"]
    publish = f"{ADMIN}/{identity}/publish"
    versions = f"{ADMIN}/{identity}/editions"
    assert get(versions, client).status_code == 403
    assert get(versions, admin).json()["items"] == []
    for _ in range(2):
        assert post(publish, admin).status_code == 204
    assert get(CATALOG, client).json()["items"][0]["edition"] == 1
    before = get(versions, admin)
    assert before["Cache-Control"] == "no-store"
    assert before.json()["count"] == 1
    assert Client().delete(publish, **bearer(admin)).status_code == 204
    updated = content | {"title": "عنوان بازبینی‌شده"}
    assert (
        Client()
        .put(f"{ADMIN}/{identity}", updated, "application/json", **bearer(admin))
        .status_code
        == 204
    )
    assert post(publish, admin).status_code == 204
    assert get(CATALOG, client).json()["items"][0]["edition"] == 2
    history = get(versions, admin).json()["items"]
    assert [item["number"] for item in history] == [2, 1]
    assert all(set(item) == {"number", "published_at", "rights_basis"} for item in history)
    assert LearningPackEdition.objects.filter(pack_id=identity).count() == 2


def test_learning_pack_rights_are_private_and_required_for_new_editions(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(752))
    Account.objects.filter(phone_index=blind_index(make_phone(752))).update(role="admin")
    client = sign_in(make_phone(753))
    content = {
        "title": "بستهٔ نمونه",
        "description": "معرفی نمونه",
        "instructor": "گروه آموزش نمونه",
        "outline": "تمرین نمونه",
        "lesson_text": "متن درس نمونه",
    }
    app = Client()
    assert post(ADMIN, admin, content | {"rights_basis": "unrecognized"}).status_code == 422
    identity = post(ADMIN, admin, content).json()["id"]
    path = f"{ADMIN}/{identity}"
    publication = f"{path}/publish"
    editions = f"{path}/editions"
    assert post(publication, admin).status_code == 409
    assert get(editions, admin).json()["count"] == 0
    for rights in ("original", "permission"):
        fields = content | {"rights_basis": rights}
        assert app.put(path, fields, "application/json", **bearer(admin)).status_code == 204
        assert get(path, admin).json()["rights_basis"] == rights
        assert get(ADMIN, admin).json()["items"][0]["rights_basis"] == rights
        # Preexisting editors that omit the new field preserve the recorded basis.
        assert app.put(path, content, "application/json", **bearer(admin)).status_code == 204
        assert post(publication, admin).status_code == 204
        assert "rights_basis" not in get(CATALOG, client).json()["items"][0]
        assert app.delete(publication, **bearer(admin)).status_code == 204
    assert get(editions, client).status_code == 403
    history = get(editions, admin).json()["items"]
    assert [(item["number"], item["rights_basis"]) for item in history] == [
        (2, "permission"),
        (1, "original"),
    ]


def test_learning_completion_is_private_and_scoped_to_the_edition(
    sign_in: Callable[..., str],
) -> None:
    admin = sign_in(make_phone(764))
    Account.objects.filter(phone_index=blind_index(make_phone(764))).update(role="admin")
    learner = sign_in(make_phone(765))
    other = sign_in(make_phone(766))
    draft = {
        **RIGHTS,
        "title": "آموزش نمونه",
        "description": "توضیح نمونه",
        "instructor": "گروه آموزش نمونه",
        "outline": "تمرین نمونه",
        "lesson_text": "متن تمرین نمونه",
        "free_access": True,
    }
    identity = post(ADMIN, admin, draft).json()["id"]
    publish = f"{ADMIN}/{identity}/publish"
    access = f"{CATALOG}/{identity}/access"
    completion = f"{CATALOG}/{identity}/completion"
    app = Client()

    def complete(token: str, edition: int, done: bool = True) -> int:
        return app.put(
            completion, {"edition": edition, "completed": done}, "application/json", **bearer(token)
        ).status_code

    assert post(publish, admin).status_code == 204
    assert complete(learner, 1) == 404
    assert post(access, learner).status_code == 204
    assert post(access, other).status_code == 204
    assert get(access, learner).json()["completed"] is False

    for _ in range(2):
        assert complete(learner, 1) == 204
    assert get(access, learner).json()["completed"] is True
    assert get(access, other).json()["completed"] is False
    assert get(access, admin).json()["completed"] is False
    assert "completed" not in get(CATALOG, learner).json()["items"][0]
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert complete(learner, 1) == 404
    assert post(publish, admin).status_code == 204
    current = get(access, learner).json()
    assert current["edition"] == 2 and current["completed"] is False
    assert complete(learner, 1) == 409
    assert complete(learner, 2) == 204
    assert get(access, learner).json()["completed"] is True
    assert complete(learner, 2, done=False) == 204
    assert get(access, learner).json()["completed"] is False
    assert complete(learner, 2) == 204
    assert app.delete(access, **bearer(learner)).status_code == 204
    assert post(access, learner).status_code == 204
    assert get(access, learner).json()["completed"] is False


@override_settings(PRELAUNCH=True)
def test_free_pack_feedback_requires_a_completed_current_edition(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(1772)
    editor = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(1773))
    other = sign_in(make_phone(1774))
    draft = {
        **RIGHTS,
        "title": "درس نمونه",
        "description": "معرفی ساختگی",
        "instructor": "مدرس نمونه",
        "outline": "خواندن نمونه",
        "lesson_text": "متن ساختگی",
        "free_access": True,
    }
    identity = post(ADMIN, editor, draft).json()["id"]
    pack = f"{CATALOG}/{identity}"
    publish = f"{ADMIN}/{identity}/publish"
    endpoint = f"{pack}/anonymous-feedback"
    assert post(publish, editor).status_code == 204
    assert post(f"{pack}/access", learner).status_code == 204
    assert get(endpoint, learner).status_code == 404
    assert get(endpoint, editor).status_code == 403
    app = Client()
    headers = bearer(learner)
    completion = {"edition": 1, "completed": True}
    assert (
        app.put(f"{pack}/completion", completion, "application/json", **headers).status_code == 204
    )
    state = get(endpoint, learner)
    assert state.status_code == 200 and state["Cache-Control"] == "no-store"
    assert state.json() == {
        "edition": 1,
        "version": "free-lesson-feedback-draft-1",
        "submitted": False,
    }
    vote = {"edition": 1, "version": state.json()["version"], "helpful": True}
    assert post(endpoint, other, vote).status_code == 404
    assert post(endpoint, learner, vote | {"version": "old"}).status_code == 422
    assert post(endpoint, learner, vote | {"helpful": 1}).status_code == 422
    assert post(endpoint, learner, vote).status_code == 204
    assert post(endpoint, learner, vote | {"helpful": False}).status_code == 204
    assert get(endpoint, learner).json()["submitted"] is True
    receipt = LearningPackFeedbackReceipt.objects.get()
    assert receipt.version == vote["version"] and receipt.submitted_at is not None
    assert learning_pack_feedback.counts(receipt.edition) == (1, 0)
    with override_settings(PRELAUNCH=False):
        assert get(endpoint, learner).status_code == 404
    LearningPackAccess.objects.update(expires_at=timezone.now())
    assert get(endpoint, learner).status_code == 404
    assert app.delete(publish, **bearer(editor)).status_code == 204
    assert post(publish, editor).status_code == 204
    assert post(endpoint, learner, vote).status_code == 404


@override_settings(PRELAUNCH=True)
def test_pack_feedback_report_only_shows_a_band_after_an_edition_closes(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(1775)
    editor = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(1776))
    draft = {
        **RIGHTS,
        "title": "درس نمونه",
        "description": "معرفی ساختگی",
        "instructor": "مدرس نمونه",
        "outline": "خواندن نمونه",
        "lesson_text": "متن ساختگی",
        "free_access": True,
    }
    identity = post(ADMIN, editor, draft).json()["id"]
    publish = f"{ADMIN}/{identity}/publish"
    path = f"{ADMIN}/{identity}/editions"
    participants = [Account.objects.create(role=Role.CLIENT) for _ in range(13)]
    pack_id = UUID(identity)

    def vote(edition: int, helpful: int, unhelpful: int) -> None:
        for index, participant in enumerate(participants[: helpful + unhelpful]):
            learning_packs.claim(participant, pack_id)
            learning_packs.finish_lesson(participant, pack_id, edition, True)
            learning_pack_feedback.submit(
                participant, pack_id, edition, learning_pack_feedback.VERSION, index < helpful
            )

    app = Client()
    assert post(publish, editor).status_code == 204
    one = f"{path}/1/feedback"
    vote(1, 6, 4)
    assert get(one, learner).status_code == 403
    assert get(one, editor).json() == {"band": "collecting"}
    assert app.delete(publish, **bearer(editor)).status_code == 204
    assert get(one, editor).json() == {"band": "suppressed"}
    assert post(publish, editor).status_code == 204
    two = f"{path}/2/feedback"
    vote(2, 8, 5)
    assert get(two, editor).json() == {"band": "collecting"}
    assert app.delete(publish, **bearer(editor)).status_code == 204
    response = get(two, editor)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert response.json() == {"band": "mostly_helpful"}
    assert get(one, editor).json() == {"band": "suppressed"}
    with override_settings(PRELAUNCH=False):
        assert get(two, editor).status_code == 404


def test_learning_pack_access_expiry_is_fixed_at_claim(
    sign_in: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = sign_in(make_phone(799))
    Account.objects.filter(phone_index=blind_index(make_phone(799))).update(role="admin")
    learner, other = (sign_in(make_phone(number)) for number in (800, 801))
    current = {
        **RIGHTS,
        "title": "بستهٔ نمونه",
        "description": "معرفی نمونه",
        "instructor": "گروه آموزش نمونه",
        "outline": "تمرین نمونه",
        "lesson_text": "متن درس نمونه",
        "free_access": True,
    }
    assert post(ADMIN, admin, current | {"free_access_days": 0}).status_code == 422
    assert (
        post(ADMIN, admin, current | {"free_access": False, "free_access_days": 2}).status_code
        == 422
    )
    identity = post(ADMIN, admin, current | {"free_access_days": 2}).json()["id"]
    draft = f"{ADMIN}/{identity}"
    publish = f"{draft}/publish"
    access = f"{CATALOG}/{identity}/access"
    completion = f"{CATALOG}/{identity}/completion"
    app = Client()
    assert app.put(draft, current, "application/json", **bearer(admin)).status_code == 204
    assert get(draft, admin).json()["free_access_days"] == 2
    assert post(publish, admin).status_code == 204
    assert get(CATALOG, learner).json()["items"][0]["free_access_days"] == 2
    now = timezone.now().replace(microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: now)
    assert post(access, learner).status_code == 204
    opened = get(access, learner).json()
    first_expiry = now + timedelta(days=2)
    assert datetime.fromisoformat(opened["expires_at"]) == first_expiry
    assert opened["lesson_text"] == current["lesson_text"]
    assert get(access, other).json()["expires_at"] is None
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert (
        app.put(
            draft, current | {"free_access_days": 7}, "application/json", **bearer(admin)
        ).status_code
        == 204
    )
    assert post(publish, admin).status_code == 204
    monkeypatch.setattr(timezone, "now", lambda: now + timedelta(days=1))
    assert post(access, learner).status_code == 204
    assert datetime.fromisoformat(get(access, learner).json()["expires_at"]) == first_expiry
    monkeypatch.setattr(timezone, "now", lambda: first_expiry)
    expired = get(access, learner).json()
    assert expired["lesson_text"] is None and expired["completed"] is False
    assert (
        app.put(
            completion, {"edition": 2, "completed": True}, "application/json", **bearer(learner)
        ).status_code
        == 404
    )
    assert post(access, learner).status_code == 204
    assert datetime.fromisoformat(
        get(access, learner).json()["expires_at"]
    ) == first_expiry + timedelta(days=7)


def test_learning_pack_price_and_term_stay_on_the_published_edition(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(861)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(862))
    draft = {
        **RIGHTS,
        "title": "دورهٔ ساختگی قیمت‌دار",
        "description": "معرفی نمونه",
        "instructor": "گروه نمونه",
        "outline": "سرفصل نمونه",
        "lesson_text": "متن درس نمونه",
    }
    offer = {"price_rial": 80000, "paid_access_days": 14}
    assert post(ADMIN, admin, draft | {"price_rial": 80000}).status_code == 422
    assert post(ADMIN, admin, draft | offer | {"free_access": True}).status_code == 422
    assert post(ADMIN, admin, draft | offer | {"price_rial": 0}).status_code == 422
    created = post(ADMIN, admin, draft | offer)
    assert created.status_code == 201
    identity = created.json()["id"]
    path = f"{ADMIN}/{identity}"
    publish = f"{path}/publish"
    app = Client()
    assert app.put(path, draft, "application/json", **bearer(admin)).status_code == 204
    assert post(publish, admin).status_code == 204
    summary = get(CATALOG, learner).json()["items"][0]
    assert (summary["price_rial"], summary["paid_access_days"]) == (80000, 14)
    assert post(f"{CATALOG}/{identity}/access", learner).status_code == 404
    assert app.delete(publish, **bearer(admin)).status_code == 204
    newer = draft | {"price_rial": 100000, "paid_access_days": 21}
    assert app.put(path, newer, "application/json", **bearer(admin)).status_code == 204
    assert post(publish, admin).status_code == 204
    history = get(f"{path}/editions", admin).json()["items"]
    assert [(item["price_rial"], item["paid_access_days"]) for item in history] == [
        (100000, 21),
        (80000, 14),
    ]


def test_educational_objectives_are_public_only_for_current_edition(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(1115)
    admin = sign_in(admin_phone)
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    learner = sign_in(make_phone(1116))
    content = {
        **RIGHTS,
        "title": "بستهٔ آزمایشی",
        "description": "معرفی ساختگی",
        "instructor": "آموزش نمونه",
        "outline": "سرفصل آزمایشی",
        "lesson_text": "متن فقط برای درس",
    }
    assert post(ADMIN, admin, content | {"objectives": [" "]}).status_code == 422
    assert post(ADMIN, admin, content | {"objectives": ["تمرین"] * 6}).status_code == 422
    first = ["مرور یک تمرین", "توضیح نتیجهٔ تمرین"]
    created = post(ADMIN, admin, content | {"objectives": ["  مرور یک تمرین  ", first[1]]})
    assert created.status_code == 201
    path = f"{ADMIN}/{created.json()['id']}"
    pub = f"{path}/publish"
    http = Client()

    assert get(CATALOG, learner).json()["items"] == []
    assert get(path, admin).json()["objectives"] == first
    assert http.put(path, content, "application/json", **bearer(admin)).status_code == 204
    assert post(pub, admin).status_code == 204
    (published,) = get(CATALOG, learner).json()["items"]
    assert published["objectives"] == first
    assert "lesson_text" not in published

    assert http.delete(pub, **bearer(admin)).status_code == 204
    second = ["نوشتن یک خلاصه"]
    assert (
        http.put(
            path, content | {"objectives": second}, "application/json", **bearer(admin)
        ).status_code
        == 204
    )
    assert post(pub, admin).status_code == 204
    assert get(CATALOG, learner).json()["items"][0]["objectives"] == second
    editions = get(f"{path}/editions", admin).json()["items"]
    assert [edition["objectives"] for edition in editions] == [second, first]
    assert all("lesson_text" not in edition for edition in editions)

    assert http.delete(pub, **bearer(admin)).status_code == 204
    assert (
        http.put(
            path, content | {"objectives": []}, "application/json", **bearer(admin)
        ).status_code
        == 204
    )
    assert get(path, admin).json()["objectives"] == []
