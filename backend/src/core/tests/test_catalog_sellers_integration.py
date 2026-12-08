from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import Account
from core.tests.conftest import bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

PUBLIC = "/api/marketplace/sellers"
EDITOR = "/api/admin/marketplace/sellers"
JSON = "application/json"


def test_marketplace_seller_publications_require_administration(
    sign_in: Callable[..., str],
) -> None:
    phone = make_phone(963)
    admin = bearer(sign_in(phone))
    visitor = bearer(sign_in(make_phone(964)))
    Account.objects.filter(phone_index=blind_index(phone)).update(role="admin")
    app = Client()
    fields = {
        "name": "ناشر نمونه",
        "description": "معرفی عمومی ناشر آموزشی نمونه",
        "kind": "publisher",
    }
    assert app.get(PUBLIC).status_code == 401
    assert app.get(EDITOR, **visitor).status_code == 403
    assert app.post(EDITOR, fields, JSON, **visitor).status_code == 403
    assert app.post(EDITOR, fields | {"kind": "invalid"}, JSON, **admin).status_code == 422
    assert app.post(EDITOR, fields | {"name": " "}, JSON, **admin).status_code == 422
    draft = app.post(EDITOR, fields, JSON, **admin)
    assert draft.status_code == 201
    identity = draft.json()["id"]
    public = f"{PUBLIC}/{identity}"
    editor = f"{EDITOR}/{identity}"
    publish = f"{editor}/publish"
    initial = app.get(EDITOR, **admin)
    assert initial["Cache-Control"] == "no-store"
    assert initial.json()["items"] == [fields | {"id": identity, "published_at": None}]
    assert app.get(public, **visitor).status_code == 404
    assert app.get(PUBLIC, **visitor).json()["items"] == []

    assert app.post(publish, **visitor).status_code == 403
    assert app.post(publish, **admin).status_code == 204
    assert app.get(public, **visitor).json() == fields | {"id": identity}
    assert app.get(f"{PUBLIC}?kind=publisher", **visitor).json()["count"] == 1
    assert app.get(f"{PUBLIC}?kind=clinic", **visitor).json()["count"] == 0
    assert app.put(editor, fields, JSON, **admin).status_code == 409
    assert app.delete(publish, **admin).status_code == 204
    assert app.get(public, **visitor).status_code == 404
    updated = fields | {"description": "متن معرفی تازه"}
    assert app.put(editor, updated, JSON, **admin).status_code == 204
    assert app.post(publish, **admin).status_code == 204
    assert app.get(public, **visitor).json() == updated | {"id": identity}
