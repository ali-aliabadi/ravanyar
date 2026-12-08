import pytest

from core import zarinpal
from core.errors import PaymentUnavailableError

pytestmark = pytest.mark.unit
AUTHORITY = "S" + "b" * 35


def test_zarinpal_requires_sandbox_authority(monkeypatch: pytest.MonkeyPatch) -> None:
    def issue(operation: str, payload: dict[str, int | str]) -> dict[str, object]:
        assert operation == "request"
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
        zarinpal, "_request", lambda *_: {"code": 100, "authority": "//elsewhere.test"}
    )
    with pytest.raises(PaymentUnavailableError):
        zarinpal.request_payment(500_000, "https://example.test/?checkout=fixture")


@pytest.mark.parametrize("code", [100, 101])
def test_zarinpal_success_requires_receipt(monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    monkeypatch.setattr(zarinpal, "_request", lambda *_: {"code": code, "ref_id": 1720})
    assert zarinpal.verify_payment(500_000, AUTHORITY) == "1720"
    monkeypatch.setattr(zarinpal, "_request", lambda *_: {"code": code})
    with pytest.raises(PaymentUnavailableError):
        zarinpal.verify_payment(500_000, AUTHORITY)
