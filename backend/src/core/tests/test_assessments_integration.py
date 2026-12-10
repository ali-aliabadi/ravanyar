import json
from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import seal
from core.crypto import aad
from core.models import (
    AccessLog,
    AssessmentResult,
    Booking,
    Purpose,
    ResourceEditorialReview,
    Review,
    Slot,
    TherapistProfile,
)
from core.planner_dates import tehran_today
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
OWN = "/api/me/record/assessments"
CLINICIAN = "/api/therapist/assessments"


def test_assessment_result_is_confirmed_and_scoped_to_its_appointment(
    sign_in: Callable[..., str],
) -> None:
    clinician, client, booking_id = session(sign_in, 662, timedelta(hours=-3))
    other, outsider, other_booking = session(sign_in, 664, timedelta(hours=2))
    result = {
        "instrument": "ابزار ساختگی",
        "assessed_on": tehran_today().isoformat(),
        "result": "نتیجهٔ ساختگی",
    }
    path = f"{CLINICIAN}/{booking_id}"
    app = Client()

    def save(route: str, who: str, payload: dict[str, str]) -> int:
        return app.put(route, payload, "application/json", **bearer(who)).status_code

    assert get(path, clinician).json()["assessment"] is None
    assert get(path, other).status_code == 404
    assert get(OWN, clinician).status_code == 403
    assert save(path, client, result) == 403
    assert save(f"{CLINICIAN}/{other_booking}", other, result) == 409
    assert (
        save(
            path,
            clinician,
            result | {"assessed_on": (tehran_today() + timedelta(days=1)).isoformat()},
        )
        == 422
    )
    assert save(path, clinician, result) == 204
    record = AssessmentResult.objects.get()
    sealed = bytes(record.payload_ct)
    assert (
        result["instrument"].encode() not in sealed and result["assessed_on"].encode() not in sealed
    )
    assert result["result"].encode() not in sealed
    record.payload_ct = seal(
        record.booking.client,
        aad("core_assessmentresult", "payload", record.pk),
        json.dumps(result).encode(),
    )
    record.save(update_fields=["payload_ct"])
    assert get(path, clinician)["Cache-Control"] == "no-store"
    assert get(path, clinician).json()["assessment"] == result
    visible = get(OWN, client)
    assert visible["Cache-Control"] == "no-store"
    assert visible.json()["items"] == [result]
    timeline = get("/api/me/record/timeline?kind=assessment", client).json()["items"]
    assert len(timeline) == 1 and timeline[0]["entry_id"] == str(record.pk)
    detail_url = f"{OWN}/{timeline[0]['entry_id']}"
    client_reads = AccessLog.objects.filter(
        actor_id=record.booking.client_id,
        subject_id=record.booking.client_id,
        purpose=Purpose.ASSESSMENT,
    )
    before = client_reads.count()
    detail = get(detail_url, client)
    assert detail["Cache-Control"] == "no-store" and detail.json() == result
    assert client_reads.count() == before + 1
    assert get(detail_url, outsider).status_code == 404
    assert get(detail_url, clinician).status_code == 403
    assert get(OWN, outsider).json()["items"] == []
    log = get("/api/me/record/access-history", client).json()["items"]
    assert any(row["purpose"] == "assessment" for row in log)
    new_slot = Slot.objects.create(
        therapist_id=Booking.objects.get(pk=other_booking).slot.therapist_id,
        start_at=timezone.now() - timedelta(days=1),
    )
    new_booking = Booking.objects.create(client_id=record.booking.client_id, slot=new_slot)
    assert get(f"{CLINICIAN}/{new_booking.pk}", other).json()["assessment"] is None
    assert save(path, other, result) == 404
    profile = TherapistProfile.objects.get(pk=record.booking.slot.therapist_id)
    TherapistProfile.objects.filter(pk=profile.pk).update(status=Review.REJECTED)
    assert get(path, clinician).status_code == 404
    TherapistProfile.objects.filter(pk=profile.pk).update(status=Review.APPROVED)
    version = "نسخهٔ ساختگی ۲"
    changed = result | {"result": "اصلاح نتیجهٔ ساختگی", "instrument_version": version}
    assert save(path, clinician, changed) == 204
    assert AssessmentResult.objects.get().pk == record.pk
    assert version.encode() not in bytes(AssessmentResult.objects.get().payload_ct)
    assert get(path, clinician).json()["assessment"] == changed
    assert get(OWN, client).json()["items"] == [changed]
    assert get(detail_url, client).json() == changed
    assert save(path, clinician, changed | {"instrument_version": " "}) == 204
    assert "instrument_version" not in get(OWN, client).json()["items"][0]
    assert app.delete(path, **bearer(other)).status_code == 404
    assert app.delete(path, **bearer(clinician)).status_code == 204
    assert get(OWN, client).json()["items"] == []
    assert get(detail_url, client).status_code == 404
    assert save(path, clinician, changed) == 204
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not AssessmentResult.objects.exists()


def test_assessment_resource_is_selected_by_the_therapist_and_respects_withdrawal(
    sign_in: Callable[..., str],
) -> None:
    clinician, owner, identity = session(sign_in, 1780, timedelta(hours=-3))
    other = sign_in(make_phone(1782))
    path = f"{CLINICIAN}/{identity}"
    app = Client()
    payload: dict[str, str | None] = {
        "instrument": "ابزار ساختگی",
        "assessed_on": tehran_today().isoformat(),
        "result": "نتیجهٔ ساختگی",
    }
    resource = "stress-guide-fa"

    def save(body: dict[str, str | None], token: str = clinician) -> int:
        return app.put(path, body, "application/json", **bearer(token)).status_code

    assert save(payload | {"resource_id": "unknown"}) == 422
    assert save(payload | {"resource_id": resource}, owner) == 403
    assert save(payload | {"resource_id": resource}) == 204
    assert get(OWN, owner).json()["items"][0]["resource"]["id"] == resource
    assert get(OWN, other).json()["items"] == []
    assert get(path, clinician).json()["assessment"]["resource"]["id"] == resource
    assert resource.encode() not in bytes(AssessmentResult.objects.get().payload_ct)
    assert save(payload | {"result": "متن به‌روزشده"}) == 204
    assert get(OWN, owner).json()["items"][0]["resource"]["id"] == resource
    assert save(payload | {"resource_id": None}) == 204
    assert "resource" not in get(OWN, owner).json()["items"][0]
    assert save(payload | {"resource_id": resource}) == 204
    ResourceEditorialReview.objects.create(resource_id=resource, withdrawn_at=timezone.now())
    assert "resource" not in get(OWN, owner).json()["items"][0]
    assert "resource" not in get(path, clinician).json()["assessment"]
    assert save(payload | {"resource_id": resource}) == 409


def test_professional_report_is_visible_only_in_the_treating_editors_scope(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 1797, timedelta(hours=-3))
    other, _, _ = session(sign_in, 1799, timedelta(hours=-3))
    path = f"{CLINICIAN}/{identity}"
    app = Client()
    result: dict[str, object] = {
        "instrument": "Synthetic instrument",
        "assessed_on": tehran_today().isoformat(),
        "result": "Synthetic client summary",
    }
    report = {"scores": "Subscale A 6", "interpretation": "Synthetic technical interpretation"}

    def save(payload: dict[str, object], token: str = therapist) -> int:
        return app.put(path, payload, "application/json", **bearer(token)).status_code

    assert save(result | {"professional": report}, client) == 403
    assert save(result | {"professional": report}, other) == 404
    assert save(result | {"professional": report}) == 204
    own = get(OWN, client)
    assert own.json()["items"] == [result]
    assert b"Subscale A" not in own.content
    assert get(path, client).status_code == 403
    result_with_report = get(path, therapist)
    assert result_with_report["Cache-Control"] == "no-store"
    assert result_with_report.json()["professional"] == report
    assert b"Subscale A" not in bytes(AssessmentResult.objects.get().payload_ct)

    assert save(result | {"result": "Changed plain-language summary"}) == 204
    assert get(path, therapist).json()["professional"] == report
    assert save(result | {"professional": None}) == 204
    assert "professional" not in get(path, therapist).json()


def test_confirmed_career_scores_follow_the_official_paper_edition(
    sign_in: Callable[..., str],
) -> None:
    clinician, client, identity = session(sign_in, 1840, timedelta(hours=-3))
    outsider = sign_in(make_phone(1842))
    path = f"{CLINICIAN}/{identity}"
    app = Client()
    report: dict[str, object] = {
        "instrument": "O*NET Interest Profiler Short Form",
        "instrument_version": "Paper v1",
        "assessed_on": tehran_today().isoformat(),
        "result": "Synthetic career exploration summary",
    }
    scores = {
        "realistic": 6,
        "investigative": 10,
        "artistic": 7,
        "social": 10,
        "enterprising": 0,
        "conventional": 2,
    }

    def save(body: dict[str, object], token: str = clinician) -> int:
        return app.put(path, body, "application/json", **bearer(token)).status_code

    scored = report | {"career_interest_scores": scores}
    assert save(scored, client) == 403
    assert save(scored | {"instrument_version": "other"}) == 422
    assert save(scored | {"career_interest_scores": scores | {"artistic": 11}}) == 422
    assert save(scored | {"career_interest_scores": scores | {"artistic": "4"}}) == 422
    assert save(scored) == 204
    assert get(path, clinician).json()["assessment"]["career_interest_scores"] == scores
    assert get(OWN, client).json()["items"][0]["career_interest_scores"] == scores
    assert get(OWN, outsider).json()["items"] == []
    assert b"investigative" not in bytes(AssessmentResult.objects.get().payload_ct)

    assert save(report | {"result": "Revised summary"}) == 204
    assert get(OWN, client).json()["items"][0]["career_interest_scores"] == scores
    assert save(report | {"career_interest_scores": None}) == 204
    assert "career_interest_scores" not in get(OWN, client).json()["items"][0]
    assert save(scored) == 204
    assert save(report | {"instrument_version": "other"}) == 204
    assert "career_interest_scores" not in get(OWN, client).json()["items"][0]
