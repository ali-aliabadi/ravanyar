from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account, WorkplaceProgram
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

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
