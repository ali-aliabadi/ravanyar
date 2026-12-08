from collections.abc import Callable

import pytest
from django.test import Client

from core.crypto import blind_index
from core.models import AccessLog, JournalEntry, Purpose
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
PATH = "/api/me/journal"
JSON = "application/json"


def test_journal_categories_stay_private_when_viewing_and_filtering(
    sign_in: Callable[..., str],
) -> None:
    client, other = (sign_in(make_phone(number)) for number in (581, 582))
    note = post(PATH, client, {"body": "یادداشت ساختگی", "category": "relationships"})
    assert note.status_code == 201
    entry = note.json()["id"]
    stored = JournalEntry.objects.get(pk=entry)
    assert b"relationships" not in bytes(stored.category_ct or b"")
    assert stored.category_index == blind_index(f"journal-category:{stored.owner_id}:relationships")
    assert get(f"{PATH}/{entry}", client).json()["category"] == "relationships"
    assert post(PATH, client, {"body": "بدون دسته"}).status_code == 201
    assert get(PATH, client).json()["count"] == 2

    browse = f"{PATH}/browse"
    result = post(browse, client, {"category": "relationships"})
    assert result["Cache-Control"] == "no-store"
    assert result.json()["items"] == [note.json()]
    assert post(browse, other, {"category": "relationships"}).json()["items"] == []
    assert get(f"{PATH}/{entry}", other).status_code == 404

    app = Client()
    label = f"{PATH}/{entry}/category"
    assert app.put(label, {"category": "sleep"}, JSON, **bearer(other)).status_code == 404
    assert app.put(label, {"category": "sleep"}, JSON, **bearer(client)).status_code == 204
    assert post(browse, client, {"category": "relationships"}).json()["count"] == 0
    assert post(browse, client, {"category": "sleep"}).json()["count"] == 1
    assert app.put(label, {"category": None}, JSON, **bearer(client)).status_code == 204
    assert get(f"{PATH}/{entry}", client).json()["category"] is None
    stored.refresh_from_db()
    assert stored.category_ct is None and stored.category_index is None
    assert AccessLog.objects.filter(purpose=Purpose.JOURNAL, actor_id=stored.owner_id).exists()
