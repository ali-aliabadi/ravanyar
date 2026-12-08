from collections.abc import Callable

import pytest

from core.tests.conftest import make_phone
from core.tests.test_call_integration import get

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_catalog_exposes_formats_and_publisher_dates(sign_in: Callable[..., str]) -> None:
    client = sign_in(make_phone(569))
    response = get("/api/resources", client)
    assert response.status_code == 200
    catalog = {item["id"]: item for item in response.json()}
    assert catalog["stress-guide-fa"]["format"] == "guide"
    assert catalog["stress-guide-fa"]["source_date"] is None
    assert catalog["stress-questions"]["format"] == "article"
    assert catalog["stress-questions"]["date_kind"] == "published"
    audio = catalog["sleep-audio"]
    assert audio["format"] == "audio" and audio["topic"] == "sleep"
    assert audio["source_date"] == "2024-03-02" and audio["date_kind"] == "reviewed"
    assert audio["url"].startswith("https://www.nhs.uk/")
