import pytest
from django.test import Client
from django.test.utils import override_settings

pytestmark = pytest.mark.unit


def test_health_is_ok_without_a_database() -> None:
    response = Client().get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "test_mode": False,
        "mock_staging": False,
        "payment_sandbox": False,
    }


@override_settings(MOCK_STAGING=True)
def test_mock_staging_is_visible_without_an_allowlist() -> None:
    assert Client().get("/api/health").json() == {
        "status": "ok",
        "test_mode": False,
        "mock_staging": True,
        "payment_sandbox": False,
    }
