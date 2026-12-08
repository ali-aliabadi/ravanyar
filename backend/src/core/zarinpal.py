"""ZarinPal v4 sandbox. The caller supplies amounts from its own database."""

import json
import re
from http.client import HTTPException, HTTPSConnection

from django.conf import settings

from core.errors import PaymentUnavailableError

SANDBOX = "sandbox.zarinpal.com"
MIN_AMOUNT = 1000  # IRR, per ZarinPal's SDK
MAX_RESPONSE = 16_384
_AUTHORITY = re.compile(r"S[A-Za-z0-9]{35}")


def enabled() -> bool:
    return bool(
        settings.PRELAUNCH and not settings.MOCK_STAGING and settings.ZARINPAL_SANDBOX_MERCHANT_ID
    )


def _request(operation: str, payload: dict[str, int | str]) -> dict[str, object]:
    body = json.dumps({"merchant_id": settings.ZARINPAL_SANDBOX_MERCHANT_ID, **payload})
    conn = HTTPSConnection(SANDBOX, timeout=8)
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


def request_payment(amount: int, callback: str) -> str:
    result = _request(
        "request",
        {
            "amount": amount,
            "currency": "IRR",
            "callback_url": callback,
            "description": "Ravanyar reservation",
        },
    )
    authority = result.get("authority")
    if (
        result.get("code") != 100
        or not isinstance(authority, str)
        or not _AUTHORITY.fullmatch(authority)
    ):
        raise PaymentUnavailableError
    return authority


def payment_url(authority: str) -> str:
    return f"https://{SANDBOX}/pg/StartPay/{authority}"


def verify_payment(amount: int, authority: str) -> str | None:
    result = _request("verify", {"amount": amount, "authority": authority})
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
