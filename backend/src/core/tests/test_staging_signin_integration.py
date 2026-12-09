"""SPEC-0002: allowlisted staging numbers sign in with a fixed code and send no SMS."""

import logging
from collections.abc import Callable, Iterator

import pytest
from django.test import Client
from django.test.utils import override_settings

from core import services
from core.models import Account, Role
from core.tests.conftest import CURRENT, bearer, make_phone

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"
TEST_PHONE = make_phone(900)
MOCK_GATE = "test-" * 8
GATE_HEADER = {"X-Ravanyar-Staging-Key": MOCK_GATE}


@pytest.fixture
def test_mode() -> Iterator[None]:
    with override_settings(TEST_PHONES=frozenset({TEST_PHONE}), TEST_CODE="424242"):
        yield


def verify(client: Client, phone: str, code: str) -> int:
    body = {"phone": phone, "code": code, "role": "therapist", **CURRENT}
    return client.post("/api/auth/verify", body, JSON).status_code


@pytest.mark.usefixtures("test_mode")
def test_test_phone_uses_fixed_code_without_sms(
    sent_codes: dict[str, str], caplog: pytest.LogCaptureFixture
) -> None:
    client = Client()
    caplog.set_level(logging.WARNING, logger="core.services")
    assert client.post("/api/auth/code", {"phone": TEST_PHONE}, JSON).status_code == 202
    assert sent_codes == {}
    assert verify(client, TEST_PHONE, "000000") == 400  # still counts as a wrong guess
    assert verify(client, TEST_PHONE, "424242") == 200
    account = Account.objects.get()
    assert f"staging test sign-in account={account.pk}" in caplog.text
    assert TEST_PHONE not in caplog.text


@pytest.mark.usefixtures("test_mode")
def test_other_numbers_still_get_a_real_sms(sent_codes: dict[str, str]) -> None:
    client, phone = Client(), make_phone(901)
    assert client.post("/api/auth/code", {"phone": phone}, JSON).status_code == 202
    assert phone in sent_codes
    if sent_codes[phone] != "424242":
        assert verify(client, phone, "424242") == 400


def test_fixed_code_does_nothing_when_test_mode_is_off(sent_codes: dict[str, str]) -> None:
    client = Client()
    client.post("/api/auth/code", {"phone": TEST_PHONE}, JSON)
    assert TEST_PHONE in sent_codes  # an ordinary number again


@override_settings(MOCK_STAGING=True, MOCK_STAGING_GATE_KEY=MOCK_GATE)
def test_mock_code_for_any_valid_mobile(sent_codes: dict[str, str]) -> None:
    client, phone = Client(headers=GATE_HEADER), make_phone(902)
    assert Client().post("/api/auth/code", {"phone": phone}, JSON).status_code == 403
    assert client.post("/api/auth/code", {"phone": phone}, JSON).status_code == 202
    assert sent_codes == {}
    assert verify(Client(), phone, phone[-6:]) == 403
    assert verify(client, phone, "999999") == 400
    assert verify(client, phone, phone[-6:]) == 200


@override_settings(
    MOCK_STAGING=True,
    MOCK_STAGING_GATE_KEY=MOCK_GATE,
    TEST_PHONES=frozenset({TEST_PHONE}),
    TEST_CODE="424242",
)
def test_mock_admin_requires_the_allowlist_and_operator_code() -> None:
    client, other_phone = Client(headers=GATE_HEADER), make_phone(903)
    admin = {"role": "admin", **CURRENT}
    assert client.post("/api/auth/code", {"phone": other_phone}, JSON).status_code == 202
    body = {"phone": other_phone, "code": other_phone[-6:], **admin}
    assert client.post("/api/auth/verify", body, JSON).status_code == 422

    assert client.post("/api/auth/code", {"phone": TEST_PHONE}, JSON).status_code == 202
    body = {"phone": TEST_PHONE, "code": TEST_PHONE[-6:], **admin}
    assert client.post("/api/auth/verify", body, JSON).status_code == 400
    body["code"] = "424242"
    assert client.post("/api/auth/verify", body, JSON).status_code == 200
    assert Account.objects.get().role == "admin"

    other_admin = make_phone(904)
    services._create(other_admin, Role.ADMIN)
    with override_settings(TEST_PHONES=frozenset({other_admin})):
        assert client.post("/api/auth/code", {"phone": other_admin}, JSON).status_code == 202
        assert verify(client, other_admin, other_admin[-6:]) == 400
        assert verify(client, other_admin, "424242") == 200


def test_mock_challenge_and_session_end_when_mode_is_disabled() -> None:
    client, phone, unverified = Client(headers=GATE_HEADER), make_phone(905), make_phone(906)
    with override_settings(MOCK_STAGING=True, MOCK_STAGING_GATE_KEY=MOCK_GATE):
        assert client.post("/api/auth/code", {"phone": phone}, JSON).status_code == 202
        body = {"phone": phone, "code": phone[-6:], "role": "client", **CURRENT}
        response = client.post("/api/auth/verify", body, JSON)
        assert response.status_code == 200
        token = response.json()["token"]
        assert client.get("/api/me", **bearer(token)).status_code == 200
        assert client.post("/api/auth/code", {"phone": unverified}, JSON).status_code == 202

    assert client.get("/api/me", **bearer(token)).status_code == 401
    assert verify(client, unverified, unverified[-6:]) == 400


def test_appointment_checkout_demo_requires_the_allowlisted_staging_client(
    sign_in: Callable[..., str],
) -> None:
    client = sign_in(TEST_PHONE)
    other = sign_in(make_phone(901))
    therapist_phone = make_phone(902)
    therapist = sign_in(therapist_phone, role="therapist")
    app = Client()
    with override_settings(TEST_PHONES=frozenset({TEST_PHONE, therapist_phone})):
        with override_settings(PRELAUNCH=False):
            assert "demo_appointment_checkout" not in app.get("/api/me", **bearer(client)).json()
        with override_settings(PRELAUNCH=True):
            response = app.get("/api/me", **bearer(client))
            assert response["Cache-Control"] == "no-store"
            assert response.json()["demo_appointment_checkout"] is True
            assert "demo_appointment_checkout" not in app.get("/api/me", **bearer(other)).json()
            assert "demo_appointment_checkout" not in app.get("/api/me", **bearer(therapist)).json()
            with override_settings(
                ZARINPAL_SANDBOX_MERCHANT_ID="test", ZARINPAL_RETURN_URL="https://example.test/"
            ):
                configured = app.get("/api/me", **bearer(client)).json()
                assert "demo_appointment_checkout" not in configured
