from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account, Review, TherapistProfile
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

ADMIN = "/api/admin/learning-packs"
INBOX = "/api/me/learning-pack-reviews"
JSON = "application/json"


def test_draft_review_is_bound_to_current_approved_reviewer_and_revision(
    sign_in: Callable[..., str],
) -> None:
    admin_phone = make_phone(1120)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    reviewer_phone = make_phone(1121)
    reviewer = bearer(sign_in(reviewer_phone, role="therapist"))
    reviewer_id = Account.objects.get(phone_index=blind_index(reviewer_phone)).pk
    other_phone = make_phone(1122)
    other = bearer(sign_in(other_phone, role="therapist"))
    other_id = Account.objects.get(phone_index=blind_index(other_phone)).pk
    TherapistProfile.objects.update_or_create(
        account_id=other_id, defaults={"status": Review.APPROVED}
    )
    learner = bearer(sign_in(make_phone(1123)))
    http = Client()
    body = {
        "title": "Synthetic educational pack",
        "description": "Synthetic educational description",
        "instructor": "Example team",
        "outline": "Fixture topics",
        "lesson_text": "Private draft lesson text",
        "worksheet_text": "Original fictional worksheet",
        "rights_basis": "original",
    }
    created = http.post(ADMIN, body, JSON, **admin)
    assert created.status_code == 201
    identity = created.json()["id"]
    path = f"{ADMIN}/{identity}"
    legacy_update = {key: value for key, value in body.items() if key != "worksheet_text"}
    assert http.put(path, legacy_update, JSON, **admin).status_code == 204
    assert http.get(path, **admin).json()["worksheet_text"] == body["worksheet_text"]
    preview = f"{INBOX}/{identity}"
    review_path = f"{path}/review"
    assert http.get(review_path, **learner).status_code == 403
    assert http.get(preview, **learner).status_code == 403
    revision = http.get(review_path, **admin).json()["revision"]
    assignment = {"reviewer_id": str(reviewer_id), "revision": revision}
    assert http.put(review_path, assignment, JSON, **admin).status_code == 404
    assert http.get(INBOX, **reviewer).status_code == 403
    TherapistProfile.objects.update_or_create(
        account_id=reviewer_id, defaults={"status": Review.APPROVED}
    )
    assert http.put(review_path, assignment, JSON, **admin).status_code == 204
    assert http.post(f"{path}/publish", **admin).status_code == 409
    assert http.get(preview, **other).status_code == 404
    inbox = http.get(INBOX, **reviewer)
    assert inbox["Cache-Control"] == "no-store"
    assert [row["id"] for row in inbox.json()["items"]] == [identity]
    assert "lesson_text" not in inbox.json()["items"][0]
    assert "worksheet_text" not in inbox.json()["items"][0]
    invitation = http.get(preview, **reviewer)
    assert invitation.json()["lesson_text"] == body["lesson_text"]
    assert invitation.json()["worksheet_text"] == body["worksheet_text"]
    assert invitation.json()["review_revision"] == revision

    assert (
        http.put(preview, {"revision": revision, "approved": False}, JSON, **reviewer).status_code
        == 204
    )
    assert http.post(f"{path}/publish", **admin).status_code == 409
    revised = body | {"worksheet_text": "Revised fictional worksheet"}
    assert http.put(path, revised, JSON, **admin).status_code == 204
    assert http.get(preview, **reviewer).status_code == 404
    assert (
        http.put(preview, {"revision": revision, "approved": True}, JSON, **reviewer).status_code
        == 404
    )
    assert http.put(review_path, assignment, JSON, **admin).status_code == 409
    revision = http.get(review_path, **admin).json()["revision"]
    assert (
        http.put(review_path, assignment | {"revision": revision}, JSON, **admin).status_code == 204
    )
    verdict = {"revision": revision, "approved": True}
    assert http.put(preview, verdict, JSON, **reviewer).status_code == 204

    TherapistProfile.objects.filter(pk=reviewer_id).update(status=Review.REJECTED)
    assert http.get(preview, **reviewer).status_code == 403
    assert http.post(f"{path}/publish", **admin).status_code == 409
    TherapistProfile.objects.filter(pk=reviewer_id).update(status=Review.APPROVED)
    assert http.post(f"{path}/publish", **admin).status_code == 204
    assert http.get(preview, **reviewer).status_code == 404
    (public,) = http.get("/api/learning-packs", **learner).json()["items"]
    assert "reviewer_id" not in public and "lesson_text" not in public
    assert "worksheet_text" not in public

    assert http.delete(f"{path}/publish", **admin).status_code == 204
    revision = http.get(review_path, **admin).json()["revision"]
    assert (
        http.put(review_path, assignment | {"revision": revision}, JSON, **admin).status_code == 204
    )
    assert http.delete("/api/me", **reviewer).status_code == 204
    orphaned = http.get(review_path, **admin).json()
    assert orphaned["reviewer_id"] is None and orphaned["status"] == "stale"
    assert http.post(f"{path}/publish", **admin).status_code == 409
    assert (
        http.put(
            review_path, {"revision": revision, "reviewer_id": None}, JSON, **admin
        ).status_code
        == 204
    )
    assert http.post(f"{path}/publish", **admin).status_code == 204


def test_review_date_follows_the_published_edition(sign_in: Callable[..., str]) -> None:
    admin_phone = make_phone(1124)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    reviewer_phone = make_phone(1125)
    reviewer = bearer(sign_in(reviewer_phone, role="therapist"))
    reviewer_id = Account.objects.get(phone_index=blind_index(reviewer_phone)).pk
    TherapistProfile.objects.update_or_create(
        account_id=reviewer_id, defaults={"status": Review.APPROVED}
    )
    app = Client()
    body = {
        "title": "Synthetic pack",
        "description": "Synthetic description",
        "instructor": "Example team",
        "outline": "Example outline",
        "lesson_text": "Example lesson",
        "rights_basis": "original",
    }
    pack_id = app.post(ADMIN, body, JSON, **admin).json()["id"]
    path = f"{ADMIN}/{pack_id}"
    publish = f"{path}/publish"
    review = f"{path}/review"
    inbox = f"{INBOX}/{pack_id}"
    revision = app.get(review, **admin).json()["revision"]
    assert (
        app.put(
            review, {"revision": revision, "reviewer_id": str(reviewer_id)}, JSON, **admin
        ).status_code
        == 204
    )
    verdict = {"revision": revision, "approved": True}
    assert app.put(inbox, verdict, JSON, **reviewer).status_code == 204
    approved_at = app.get(review, **admin).json()["reviewed_at"]
    assert approved_at
    assert app.put(inbox, verdict, JSON, **reviewer).status_code == 204
    assert app.get(review, **admin).json()["reviewed_at"] == approved_at
    assert app.post(publish, **admin).status_code == 204
    summary = app.get("/api/learning-packs", **reviewer).json()["items"][0]
    assert summary["reviewed_at"] == approved_at and "reviewer_id" not in summary

    assert app.delete("/api/me", **reviewer).status_code == 204
    assert app.get("/api/learning-packs", **admin).json()["items"][0]["reviewed_at"] == approved_at
    assert app.delete(publish, **admin).status_code == 204
    draft = app.get(review, **admin).json()
    assert draft["reviewed_at"] is None and draft["status"] == "stale"
    assert (
        app.put(
            review, {"revision": draft["revision"], "reviewer_id": None}, JSON, **admin
        ).status_code
        == 204
    )
    assert app.post(publish, **admin).status_code == 204
    assert app.get("/api/learning-packs", **admin).json()["items"][0]["reviewed_at"] is None
    second, first = app.get(f"{path}/editions", **admin).json()["items"]
    assert "reviewed_at" not in second and first["reviewed_at"] == approved_at
    assert "reviewer_id" not in first
