from collections.abc import Callable

import pytest
from django.test import Client

from core.models import AccessLog, Account, Purpose
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PROGRESS = "/api/me/academic-study-progress"


def test_academic_marks_are_private_reversible_and_erased_with_the_account(
    sign_in: Callable[..., str],
) -> None:
    learner = sign_in(make_phone(1850))
    other = sign_in(make_phone(1851))
    teacher = sign_in(make_phone(1852), role="therapist")
    client = Client()

    def mark(token: str, material: str, studied: object) -> int:
        return client.put(
            f"{PROGRESS}/{material}", {"studied": studied}, "application/json", **bearer(token)
        ).status_code

    assert get(PROGRESS, learner).json() == []
    assert client.get(PROGRESS).status_code == 401
    assert get(PROGRESS, teacher).status_code == 403
    assert mark(teacher, "new-job", True) == 403
    assert mark(learner, "unknown-material", True) == 422
    assert mark(learner, "new-job", "yes") == 422
    assert mark(learner, "new-job", True) == 204
    assert mark(learner, "preregistration", True) == 204
    assert mark(learner, "preregistration", True) == 204
    progress = get(PROGRESS, learner)
    assert progress["Cache-Control"] == "no-store"
    assert set(progress.json()) == {"new-job", "preregistration"}
    assert get(PROGRESS, other).json() == []
    assert get("/api/me/explore-progress", learner).json() == {"items": {}}

    owner = Account.objects.get(academic_study_ct__isnull=False)
    assert owner.academic_study_ct is not None
    assert b"new-job" not in bytes(owner.academic_study_ct)
    assert AccessLog.objects.filter(actor=owner, subject=owner, purpose=Purpose.EXPLORE).exists()
    assert mark(learner, "new-job", False) == 204
    assert get(PROGRESS, learner).json() == ["preregistration"]
    assert mark(learner, "preregistration", False) == 204
    owner.refresh_from_db()
    assert owner.academic_study_ct is None

    assert mark(learner, "new-job", True) == 204
    assert client.delete("/api/me", **bearer(learner)).status_code == 204
    owner.refresh_from_db()
    assert owner.academic_study_ct is None and owner.wrapped_key is None
    assert get(PROGRESS, learner).status_code == 401
