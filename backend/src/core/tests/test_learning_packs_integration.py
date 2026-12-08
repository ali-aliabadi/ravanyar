from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account, LearningPackAccess, LearningPackEdition
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
ADMIN = "/api/admin/learning-packs"
CATALOG = "/api/learning-packs"


def test_learning_pack_publication_preserves_editor_boundary(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(642))
    Account.objects.filter(phone_index=blind_index(make_phone(642))).update(role="admin")
    client = sign_in(make_phone(643))
    pack = {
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
        "title": "آموزش ساختگی",
        "description": "معرفی نمونه",
        "instructor": "مدرس نمونه",
        "outline": "تمرین اول",
        "lesson_text": "متن کامل تمرین نمونه",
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
    assert get(access, learner).json()["lesson_text"] is None
    for _ in range(2):
        assert post(access, learner).status_code == 204
    grant = LearningPackAccess.objects.get()
    assert grant.pack_index != identity
    item = get(access, learner)
    assert item["Cache-Control"] == "no-store"
    assert item.json()["lesson_text"] == fields["lesson_text"]
    assert get(access, other).json()["lesson_text"] is None
    assert app.delete(access, **bearer(other)).status_code == 204
    assert LearningPackAccess.objects.filter(pk=grant.pk).exists()
    assert app.delete(publish, **bearer(admin)).status_code == 204
    assert get(access, learner).status_code == 404
    assert post(publish, admin).status_code == 204
    assert app.delete(access, **bearer(learner)).status_code == 204
    assert get(access, learner).json()["lesson_text"] is None
    assert post(access, learner).status_code == 204
    assert app.delete("/api/me", **bearer(learner)).status_code == 204
    assert not LearningPackAccess.objects.exists()
    assert get(access, learner).status_code == 401


def test_learning_pack_editions_follow_publication_transitions(sign_in: Callable[..., str]) -> None:
    admin = sign_in(make_phone(747))
    Account.objects.filter(phone_index=blind_index(make_phone(747))).update(role="admin")
    client = sign_in(make_phone(748))
    content = {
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
    assert all(set(item) == {"number", "published_at"} for item in history)
    assert LearningPackEdition.objects.filter(pack_id=identity).count() == 2
