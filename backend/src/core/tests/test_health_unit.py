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


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID="synthetic",
    ZARINPAL_LIVE_RETURN_URL="https://example.test/api/payments/zarinpal/return",
    ZARINPAL_LIVE_BOOKING_CHECKOUT=True,
)
def test_health_reports_new_live_checkout_separately_from_verification() -> None:
    app = Client()
    health = app.get("/api/health").json()
    assert health["payment_live"] and health["payment_live_verification"]
    assert not health["payment_sandbox"]
    with override_settings(ZARINPAL_LIVE_BOOKING_CHECKOUT=False):
        paused = app.get("/api/health").json()
        assert "payment_live" not in paused and paused["payment_live_verification"]
