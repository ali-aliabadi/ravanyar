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
    guide = catalog["stress-guide-fa"]
    assert guide["format"] == "guide" and guide["source_date"] is None
    assert guide["url"] == "https://www.who.int/publications/i/item/9789240003927"
    assert guide["original_author"] == "Russ Harris"
    assert guide["author_credit_url"].startswith("https://iris.who.int/")
    assert catalog["stress-questions"]["format"] == "article"
    assert catalog["stress-questions"]["date_kind"] == "published"
    audio = catalog["sleep-audio"]
    assert audio["format"] == "audio" and audio["topic"] == "sleep"
    assert audio["source_date"] == "2024-03-02" and audio["date_kind"] == "reviewed"
    assert audio["url"].startswith("https://www.nhs.uk/")
    assert audio["original_author"] is None
    assert audio["audience"] == "general" and audio["difficulty"] == "introductory"
    professional = catalog["community-mental-health"]
    assert professional["audience"] == "professional" and professional["difficulty"] == "in_depth"
    assert professional["url"] == "https://www.who.int/publications/i/item/9789240025707"
    assert professional["source_date"] == "2021-06-09"
    video = catalog["stress-video"]
    assert video["format"] == "video" and video["topic"] == "stress"
    assert video["source_date"] == "2020-11-04" and video["date_kind"] == "published"
    assert video["editorial_reviewed_at"] is None
    book = catalog["self-help-handbook"]
    assert book["format"] == "book" and book["audience"] == "professional"
    assert book["url"] == "https://www.who.int/publications/i/item/9789240120785"
    assert book["source_date"] == "2026-06-01" and book["date_kind"] == "published"
    podcast = catalog["loneliness-podcast"]
    assert podcast["format"] == "podcast" and podcast["topic"] == "wellbeing"
    assert podcast["source_date"] == "2026-08-24" and podcast["date_kind"] == "published"
    assert podcast["url"] == (
        "https://www.who.int/podcasts/series/off-the-record/"
        "episode-2-the-body-keeps-the-score-loneliness-and-your-health"
    )
    assert podcast["editorial_reviewed_at"] is None
    caregivers = catalog["teen-support-fa"]
    assert caregivers["language"] == "فارسی" and caregivers["audience"] == "caregivers"
    assert caregivers["source_date"] == "2025-08-17" and caregivers["date_kind"] == "published"
    assert caregivers["url"].startswith("https://www.unicef.org/iran/")
    assert caregivers["editorial_reviewed_at"] is None
