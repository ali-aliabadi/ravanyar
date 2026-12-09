from collections.abc import Callable

import pytest
from django.test import Client
from django.utils import timezone

from core.crypto import blind_index
from core.models import Account, ResourceEditorialReview, Review, TherapistProfile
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
        "worksheet_download_allowed": True,
        "rights_basis": "original",
    }
    created = http.post(ADMIN, body, JSON, **admin)
    assert created.status_code == 201
    identity = created.json()["id"]
    path = f"{ADMIN}/{identity}"
    legacy_update = {key: value for key, value in body.items() if not key.startswith("worksheet_")}
    assert http.put(path, legacy_update, JSON, **admin).status_code == 204
    stored = http.get(path, **admin).json()
    assert stored["worksheet_text"] == body["worksheet_text"]
    assert stored["worksheet_download_allowed"] is True
    assert http.post(f"{path}/publish", **admin).status_code == 409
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

    changes = {"revision": revision, "approved": False}
    suggested = changes | {"issue": "sources"}
    assert http.put(preview, suggested, JSON, **other).status_code == 404
    assert http.put(preview, changes | {"issue": "arbitrary"}, JSON, **reviewer).status_code == 422
    assert http.put(preview, suggested | {"approved": True}, JSON, **reviewer).status_code == 422
    assert http.put(preview, suggested, JSON, **reviewer).status_code == 204
    assert http.get(preview, **reviewer).json()["review_issue"] == "sources"
    assert http.get(review_path, **admin).json()["review_issue"] == "sources"
    assert "review_issue" not in http.get(INBOX, **reviewer).json()["items"][0]
    assert (
        http.put(preview, {"revision": revision, "approved": False}, JSON, **reviewer).status_code
        == 204
    )
    assert http.get(review_path, **admin).json()["review_issue"] == ""
    assert http.put(preview, suggested, JSON, **reviewer).status_code == 204
    assert http.post(f"{path}/publish", **admin).status_code == 409
    revised = body | {"worksheet_text": "Revised fictional worksheet"}
    assert http.put(path, revised, JSON, **admin).status_code == 204
    assert http.get(review_path, **admin).json()["review_issue"] == ""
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
    assert (
        http.put(preview, suggested | {"revision": revision}, JSON, **reviewer).status_code == 204
    )
    assert http.put(preview, verdict, JSON, **reviewer).status_code == 204
    assert http.get(review_path, **admin).json()["review_issue"] == ""

    TherapistProfile.objects.filter(pk=reviewer_id).update(status=Review.REJECTED)
    assert http.get(preview, **reviewer).status_code == 403
    assert http.post(f"{path}/publish", **admin).status_code == 409
    TherapistProfile.objects.filter(pk=reviewer_id).update(status=Review.APPROVED)
    assert http.post(f"{path}/publish", **admin).status_code == 204
    assert http.get(preview, **reviewer).status_code == 404
    (public,) = http.get("/api/learning-packs", **learner).json()["items"]
    assert "reviewer_id" not in public and "lesson_text" not in public
    assert "review_issue" not in public
    assert "worksheet_text" not in public
    assert "worksheet_download_allowed" not in public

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
    assert http.post(f"{path}/publish", **admin).status_code == 409
    read_only = revised | {"worksheet_download_allowed": False}
    assert http.put(path, read_only, JSON, **admin).status_code == 204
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


@pytest.mark.parametrize("paid", [False, True])
def test_reviewed_pack_media_follows_access_and_edition(
    sign_in: Callable[..., str], paid: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin_phone = make_phone(1810)
    admin = bearer(sign_in(admin_phone))
    Account.objects.filter(phone_index=blind_index(admin_phone)).update(role="admin")
    reviewer_phone = make_phone(1811)
    reviewer = bearer(sign_in(reviewer_phone, role="therapist"))
    reviewer_id = Account.objects.get(phone_index=blind_index(reviewer_phone)).pk
    TherapistProfile.objects.create(account_id=reviewer_id, status=Review.APPROVED)
    learner_phone = make_phone(1812)
    learner = bearer(sign_in(learner_phone))
    other = bearer(sign_in(make_phone(1813)))
    monkeypatch.setattr("django.conf.settings.PRELAUNCH", True)
    monkeypatch.setattr("django.conf.settings.TEST_PHONES", {learner_phone})

    http = Client()
    arts_topic = "identity" if paid else "emotion"
    draft: dict[str, object] = {
        "title": "Original percussion exercise",
        "description": "Private teaching material",
        "instructor": "Ravanyar",
        "outline": "Listening",
        "lesson_text": "An original exercise with a short cue.",
        "worksheet_text": "تمرین نمونه",
        "worksheet_download_allowed": True,
        "rights_basis": "original",
        "audio_id": "listening-cues-v1",
        "video_id": "visual-cues-v1",
        "arts_topic": arts_topic,
        "source_id": "stress-guide-fa",
        "free_access": not paid,
    }
    if paid:
        draft |= {"price_rial": 250000, "paid_access_days": 4}
    identity = http.post(ADMIN, draft, JSON, **admin).json()["id"]
    pack = f"{ADMIN}/{identity}"
    review = f"{pack}/review"
    reviewer_draft = f"{INBOX}/{identity}"
    publish = f"{pack}/publish"
    access = f"/api/learning-packs/{identity}/access"
    related = f"/api/learning-packs?arts_topic={arts_topic}"
    assert not http.get(related, **learner).json()["items"]
    assert http.get("/api/learning-packs?arts_topic=unlisted", **learner).status_code == 422

    def approve(*, downloads: bool) -> None:
        revision = http.get(review, **admin).json()["revision"]
        assignment = {"reviewer_id": str(reviewer_id), "revision": revision}
        assert http.put(review, assignment, JSON, **admin).status_code == 204
        audio = http.get(f"{reviewer_draft}/audio", **reviewer)
        assert audio.status_code == 200 and audio.content.startswith(b"RIFF")
        assert http.get(f"{reviewer_draft}/audio", **learner).status_code == 403
        preview = http.get(reviewer_draft, **reviewer).json()
        assert preview["worksheet_download_allowed"] is downloads
        assert preview["source_resource"]["id"] in {"stress-guide-fa", "sleep-guide"}
        if preview["video_id"]:
            video = http.get(f"{reviewer_draft}/video", **reviewer)
            assert video.status_code == 200 and video.content[4:8] == b"ftyp"
            assert "X-Ravanyar-Video-Code" not in video
            assert http.get(f"{reviewer_draft}/video", **learner).status_code == 403
        verdict = {"revision": revision, "approved": True}
        assert http.put(reviewer_draft, verdict, JSON, **reviewer).status_code == 204

    assert http.post(publish, **admin).status_code == 409
    approve(downloads=True)
    withdrawal = ResourceEditorialReview.objects.create(
        resource_id="stress-guide-fa", withdrawn_at=timezone.now()
    )
    assert http.post(publish, **admin).status_code == 409
    withdrawal.delete()
    assert http.post(publish, **admin).status_code == 204
    assert http.get(f"{reviewer_draft}/audio", **reviewer).status_code == 404
    assert "audio_id" not in http.get("/api/learning-packs", **learner).json()["items"][0]
    assert "video_id" not in http.get("/api/learning-packs", **learner).json()["items"][0]
    assert [item["id"] for item in http.get(related, **learner).json()["items"]] == [identity]
    if paid:
        purchases = "/api/me/learning-pack-purchases"
        offer = {"pack_id": identity, "edition": 1, "expected_amount": 250000}
        receipt = http.post(f"{purchases}/test-order", offer, JSON, **learner)
        assert receipt.status_code == 201
        lesson = f"{purchases}/{receipt.json()['id']}/lesson"
        url = f"{lesson}/audio"
        video_url = f"{lesson}/video"
        worksheet_url = f"{lesson}/worksheet"
        assert http.get(url, **other).status_code == 404
        assert http.get(video_url, **other).status_code == 404
        assert http.get(worksheet_url, **other).status_code == 404
    else:
        lesson = access
        url = f"{access}/audio?edition=1"
        video_url = f"{access}/video?edition=1"
        worksheet_url = f"{access}/worksheet?edition=1"
        assert "audio_id" not in http.get(lesson, **learner).json()
        assert "video_id" not in http.get(lesson, **learner).json()
        assert "arts_topic" not in http.get(lesson, **learner).json()
        assert "source_resource" not in http.get(lesson, **learner).json()
        assert http.get(url, **learner).status_code == 404
        assert http.get(video_url, **learner).status_code == 404
        assert http.get(worksheet_url, **learner).status_code == 404
        assert http.post(access, **learner).status_code == 204

    assert http.get(url).status_code == 401
    assert http.get(lesson, **learner).json()["audio_id"] == "listening-cues-v1"
    played = http.get(url, **learner)
    assert played.status_code == 200 and played.content.startswith(b"RIFF")
    assert played["Content-Type"] == "audio/wav"
    assert "no-store" in played["Cache-Control"]
    assert http.get(video_url).status_code == 401
    assert http.get(lesson, **learner).json()["video_id"] == "visual-cues-v1"
    assert http.get(lesson, **learner).json()["arts_topic"] == arts_topic
    assert http.get(lesson, **learner).json()["source_resource"]["id"] == "stress-guide-fa"
    withdrawal = ResourceEditorialReview.objects.create(
        resource_id="stress-guide-fa", withdrawn_at=timezone.now()
    )
    assert "source_resource" not in http.get(lesson, **learner).json()
    withdrawal.delete()
    played_video = http.get(video_url, **learner)
    assert played_video.status_code == 200 and played_video.content[4:8] == b"ftyp"
    assert played_video["Content-Type"] == "video/mp4"
    assert "no-store" in played_video["Cache-Control"]
    video_copy = played_video["X-Ravanyar-Video-Code"]
    assert video_copy.startswith("RVV-") and len(video_copy) == 28
    assert learner_phone not in video_copy
    assert http.get(video_url, **learner)["X-Ravanyar-Video-Code"] == video_copy
    assert http.get(worksheet_url).status_code == 401
    assert http.get(lesson, **learner).json()["worksheet_download_allowed"] is True
    worksheet = http.get(worksheet_url, **learner)
    assert worksheet.status_code == 200
    text, code_line = worksheet.content.decode().strip().split("\n\n")
    assert text == draft["worksheet_text"]
    prefix, code = code_line.rsplit(" ", 1)
    assert prefix == "Ravanyar"
    assert code.startswith("RV-") and len(code) == 27
    assert learner_phone not in code_line
    assert http.get(worksheet_url, **learner).content == worksheet.content
    if not paid:
        assert http.post(access, **other).status_code == 204
        assert http.get(video_url, **other)["X-Ravanyar-Video-Code"] != video_copy
        other_copy = http.get(worksheet_url, **other)
        assert other_copy.status_code == 200 and other_copy.content != worksheet.content
    assert worksheet["Content-Type"] == "text/plain; charset=utf-8"
    assert worksheet["Content-Disposition"] == 'attachment; filename="worksheet.txt"'
    assert "no-store" in worksheet["Cache-Control"]

    assert http.delete(publish, **admin).status_code == 204
    update = draft | {
        "audio_id": "listening-pauses-v1",
        "video_id": "",
        "worksheet_download_allowed": False,
        "arts_topic": "grief",
        "source_id": "sleep-guide",
    }
    assert http.put(pack, update, JSON, **admin).status_code == 204
    assert http.post(publish, **admin).status_code == 409
    approve(downloads=False)
    assert http.post(publish, **admin).status_code == 204
    assert not http.get(related, **learner).json()["items"]
    if paid:
        assert http.get(lesson, **learner).json()["arts_topic"] == arts_topic
        assert http.get(lesson, **learner).json()["source_resource"]["id"] == "stress-guide-fa"
        assert http.get(url, **learner).content == played.content
        assert http.get(video_url, **learner).content == played_video.content
        assert http.get(worksheet_url, **learner).content == worksheet.content
    else:
        assert http.get(lesson, **learner).json()["arts_topic"] == "grief"
        assert http.get(lesson, **learner).json()["source_resource"]["id"] == "sleep-guide"
        assert http.get(url, **learner).status_code == 404
        assert http.get(video_url, **learner).status_code == 404
        assert http.get(f"{access}/video?edition=2", **learner).status_code == 404
        assert http.get(worksheet_url, **learner).status_code == 404
        assert http.get(f"{access}/worksheet?edition=2", **learner).status_code == 404
        assert http.get(lesson, **learner).json()["worksheet_text"] == draft["worksheet_text"]
        current = http.get(f"{access}/audio?edition=2", **learner)
        assert current.status_code == 200 and current.content != played.content
        assert http.delete(access, **learner).status_code == 204
        assert http.get(f"{access}/audio?edition=2", **learner).status_code == 404
        assert http.delete(publish, **admin).status_code == 204
        assert http.put(pack, draft, JSON, **admin).status_code == 204
        approve(downloads=True)
        assert http.post(publish, **admin).status_code == 204
        assert http.post(access, **learner).status_code == 204
        third_copy = http.get(f"{access}/worksheet?edition=3", **learner)
        assert third_copy.status_code == 200 and third_copy.content != worksheet.content
