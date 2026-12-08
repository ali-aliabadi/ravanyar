import json
from types import SimpleNamespace

import pytest
from django.test import override_settings

from core import zarinpal
from core.errors import PaymentUnavailableError

pytestmark = pytest.mark.unit
AUTHORITY = "S" + "b" * 35
LIVE_AUTHORITY = "A" + "b" * 35
CALLBACK = "https://example.test/?checkout=fixture"


def test_zarinpal_requires_sandbox_authority(monkeypatch: pytest.MonkeyPatch) -> None:
    def issue(
        operation: str, payload: dict[str, int | str], *, mode: zarinpal.Mode
    ) -> dict[str, object]:
        assert operation == "request"
        assert mode == zarinpal.Mode.SANDBOX
        assert payload == {
            "amount": 500_000,
            "currency": "IRR",
            "callback_url": "https://example.test/?checkout=fixture",
            "description": "Ravanyar reservation",
        }
        return {"code": 100, "authority": AUTHORITY}

    monkeypatch.setattr(zarinpal, "_request", issue)
    assert zarinpal.request_payment(500_000, "https://example.test/?checkout=fixture") == AUTHORITY
    monkeypatch.setattr(
        zarinpal, "_request", lambda *_, **__: {"code": 100, "authority": "//elsewhere.test"}
    )
    with pytest.raises(PaymentUnavailableError):
        zarinpal.request_payment(500_000, "https://example.test/?checkout=fixture")


@pytest.mark.parametrize("code", [100, 101])
def test_zarinpal_success_requires_receipt(monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    monkeypatch.setattr(zarinpal, "_request", lambda *_, **__: {"code": code, "ref_id": 1720})
    assert zarinpal.verify_payment(500_000, AUTHORITY) == "1720"
    monkeypatch.setattr(zarinpal, "_request", lambda *_, **__: {"code": code})
    with pytest.raises(PaymentUnavailableError):
        zarinpal.verify_payment(500_000, AUTHORITY)


@override_settings(
    PRELAUNCH=False,
    MOCK_STAGING=False,
    ZARINPAL_LIVE_MERCHANT_ID="test-live-value",
    ZARINPAL_SANDBOX_MERCHANT_ID="test-sandbox-value",
)
def test_live_transport_pins_host_and_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[tuple[str, str, dict[str, object]]] = []

    class Connection:
        def __init__(self, host: str, timeout: int) -> None:
            self.host = host
            assert timeout == 8

        def request(self, method: str, path: str, body: str, headers: dict[str, str]) -> None:
            assert method == "POST" and headers["Content-Type"] == "application/json"
            requests.append((self.host, path, json.loads(body)))

        def getresponse(self) -> SimpleNamespace:
            _, path, _ = requests[-1]
            data = (
                {"code": 100, "authority": LIVE_AUTHORITY}
                if path.endswith("request.json")
                else {"code": 101, "ref_id": 1720, "card_pan": "never-stored"}
            )
            return SimpleNamespace(status=200, read=lambda _: json.dumps({"data": data}).encode())

        def close(self) -> None:
            return

    monkeypatch.setattr(zarinpal, "HTTPSConnection", Connection)
    mode = zarinpal.Mode.LIVE
    assert zarinpal.request_payment(500_000, CALLBACK, mode=mode) == LIVE_AUTHORITY
    assert zarinpal.payment_url(LIVE_AUTHORITY, mode=mode) == (
        f"https://payment.zarinpal.com/pg/StartPay/{LIVE_AUTHORITY}"
    )
    assert zarinpal.verify_payment(500_000, LIVE_AUTHORITY, mode=mode) == "1720"
    with pytest.raises(PaymentUnavailableError):
        zarinpal.verify_payment(500_000, AUTHORITY, mode=mode)
    with pytest.raises(PaymentUnavailableError):
        zarinpal.payment_url(LIVE_AUTHORITY)
    assert requests == [
        (
            "payment.zarinpal.com",
            "/pg/v4/payment/request.json",
            {
                "merchant_id": "test-live-value",
                "amount": 500_000,
                "currency": "IRR",
                "callback_url": CALLBACK,
                "description": "Ravanyar reservation",
            },
        ),
        (
            "payment.zarinpal.com",
            "/pg/v4/payment/verify.json",
            {"merchant_id": "test-live-value", "amount": 500_000, "authority": LIVE_AUTHORITY},
        ),
    ]


@pytest.mark.parametrize(
    ("prelaunch", "mock_staging", "merchant"),
    [(True, False, "test-live-value"), (False, True, "test-live-value"), (False, False, "")],
)
def test_live_transport_stops_before_network_when_disabled(
    monkeypatch: pytest.MonkeyPatch, prelaunch: bool, mock_staging: bool, merchant: str
) -> None:
    def connect(*args: object, **kwargs: object) -> None:
        pytest.fail("Disabled live transport attempted a network request")

    monkeypatch.setattr(zarinpal, "HTTPSConnection", connect)
    with (
        override_settings(
            PRELAUNCH=prelaunch, MOCK_STAGING=mock_staging, ZARINPAL_LIVE_MERCHANT_ID=merchant
        ),
        pytest.raises(PaymentUnavailableError),
    ):
        zarinpal.request_payment(500_000, CALLBACK, mode=zarinpal.Mode.LIVE)
