"""ZarinPal v4. The caller supplies amounts from its own database."""

import json
import re
from enum import StrEnum
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings

from core.crypto import blind_index
from core.errors import PaymentUnavailableError

SANDBOX = "sandbox.zarinpal.com"
LIVE = "payment.zarinpal.com"
BROWSER_RETURN_PATH = "/api/payments/zarinpal/return"
MIN_AMOUNT = 1000  # IRR, per ZarinPal's SDK
MAX_RESPONSE = 16_384


class Mode(StrEnum):
    SANDBOX = "sandbox"
    LIVE = "live"


_HOSTS = {Mode.SANDBOX: SANDBOX, Mode.LIVE: LIVE}
_AUTHORITY = {
    Mode.SANDBOX: re.compile(r"S[A-Za-z0-9]{35}"),
    Mode.LIVE: re.compile(r"A[A-Za-z0-9]{35}"),
}


def enabled() -> bool:
    return bool(
        settings.PRELAUNCH and not settings.MOCK_STAGING and settings.ZARINPAL_SANDBOX_MERCHANT_ID
    )


def live_enabled() -> bool:
    return bool(
        not settings.PRELAUNCH and not settings.MOCK_STAGING and settings.ZARINPAL_LIVE_MERCHANT_ID
    )


def appointment_mode() -> Mode | None:
    return _checkout_mode(settings.ZARINPAL_LIVE_BOOKING_CHECKOUT)


def learning_pack_mode() -> Mode | None:
    return _checkout_mode(settings.ZARINPAL_LIVE_LEARNING_CHECKOUT)


def workshop_mode() -> Mode | None:
    return _checkout_mode(settings.ZARINPAL_LIVE_WORKSHOP_CHECKOUT)


def marketplace_mode() -> Mode | None:
    return _checkout_mode(settings.ZARINPAL_LIVE_MARKETPLACE_CHECKOUT)


def _checkout_mode(allow_live: bool) -> Mode | None:
    if live_enabled() and allow_live and settings.ZARINPAL_LIVE_RETURN_URL:
        return Mode.LIVE
    return Mode.SANDBOX if enabled() else None


def account_fingerprint(mode: Mode) -> str:
    if mode == Mode.LIVE:
        return blind_index(f"zarinpal-live:merchant:{settings.ZARINPAL_LIVE_MERCHANT_ID}")
    return ""


def can_verify(mode: Mode, account_index: str) -> bool:
    if mode == Mode.SANDBOX:
        return enabled()
    return live_enabled() and account_index == account_fingerprint(mode)


def return_url(mode: Mode, checkout_key: str, identity: UUID) -> str:
    base = settings.ZARINPAL_LIVE_RETURN_URL if mode == Mode.LIVE else settings.ZARINPAL_RETURN_URL
    if mode == Mode.SANDBOX and checkout_key == "checkout":
        base = base.rstrip("/") + BROWSER_RETURN_PATH
    return f"{base}?{urlencode({checkout_key: identity})}"


def _request(operation: str, payload: dict[str, int | str], *, mode: Mode) -> dict[str, object]:
    if mode == Mode.LIVE and not live_enabled():
        raise PaymentUnavailableError
    merchant = (
        settings.ZARINPAL_LIVE_MERCHANT_ID
        if mode == Mode.LIVE
        else settings.ZARINPAL_SANDBOX_MERCHANT_ID
    )
    body = json.dumps({"merchant_id": merchant, **payload})
    conn = HTTPSConnection(_HOSTS[mode], timeout=8)
    try:
        conn.request(
            "POST",
            f"/pg/v4/payment/{operation}.json",
            body,
            {"Content-Type": "application/json", "Accept": "application/json"},
        )
        response = conn.getresponse()
        content = response.read(MAX_RESPONSE + 1)
        if response.status >= 500 or len(content) > MAX_RESPONSE:
            raise PaymentUnavailableError
        parsed = json.loads(content)
    except (OSError, HTTPException, ValueError) as exc:
        raise PaymentUnavailableError from exc
    finally:
        conn.close()
    if not isinstance(parsed, dict):
        raise PaymentUnavailableError
    data = parsed.get("data")
    if 200 <= response.status < 300 and isinstance(data, dict):
        return data
    errors = parsed.get("errors")
    if isinstance(errors, dict) and type(errors.get("code")) is int and errors["code"] < 0:
        return errors
    raise PaymentUnavailableError


def request_payment(amount: int, callback: str, *, mode: Mode = Mode.SANDBOX) -> str:
    result = _request(
        "request",
        {
            "amount": amount,
            "currency": "IRR",
            "callback_url": callback,
            "description": "Ravanyar reservation",
        },
        mode=mode,
    )
    authority = result.get("authority")
    if (
        result.get("code") != 100
        or not isinstance(authority, str)
        or not _AUTHORITY[mode].fullmatch(authority)
    ):
        raise PaymentUnavailableError
    return authority


def payment_url(authority: str, *, mode: Mode = Mode.SANDBOX) -> str:
    if not _AUTHORITY[mode].fullmatch(authority):
        raise PaymentUnavailableError
    return f"https://{_HOSTS[mode]}/pg/StartPay/{authority}"


def verify_payment(amount: int, authority: str, *, mode: Mode = Mode.SANDBOX) -> str | None:
    if not _AUTHORITY[mode].fullmatch(authority):
        raise PaymentUnavailableError
    result = _request("verify", {"amount": amount, "authority": authority}, mode=mode)
    code = result.get("code")
    if type(code) is not int:
        raise PaymentUnavailableError
    if code not in (100, 101):
        return None
    reference = result.get("ref_id")
    if type(reference) is not int and not isinstance(reference, str):
        raise PaymentUnavailableError
    value = str(reference)
    if not re.fullmatch(r"[0-9]{1,40}", value) or int(value) <= 0:
        raise PaymentUnavailableError
    return value
