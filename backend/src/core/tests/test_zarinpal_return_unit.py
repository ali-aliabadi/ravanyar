import asyncio
from uuid import UUID

import pytest
from asgiref.typing import ASGIReceiveEvent, ASGISendEvent, HTTPScope
from django.test import Client, override_settings

from config.asgi import _checkout_return_query, application
from core.zarinpal import BROWSER_RETURN_PATH

pytestmark = pytest.mark.unit
CHECKOUT = UUID("00000000-0000-4000-8000-000000000171")
FOREIGN = "synthetic-hidden-authority"


def test_return_query_discards_untrusted_fields_and_ambiguity() -> None:
    query = f"checkout={CHECKOUT}&Authority={FOREIGN}&Status=OK&next=//bad.example"
    assert _checkout_return_query(query.encode()) == f"checkout={CHECKOUT}&status=OK".encode()
    ambiguous = f"checkout={CHECKOUT}&Status=NOK&Status=OK"
    assert _checkout_return_query(ambiguous.encode()) == f"checkout={CHECKOUT}".encode()
    assert _checkout_return_query(b"checkout=//bad.example&Authority=fixture") == b""
    assert _checkout_return_query(b"checkout=" + b"X" * 3000) == b""
    learning = f"learning_checkout={CHECKOUT}&Authority={FOREIGN}&Status=OK"
    assert _checkout_return_query(learning.encode()) == (
        f"learning_checkout={CHECKOUT}&status=OK".encode()
    )
    assert _checkout_return_query(f"checkout=&{learning}".encode()) == b""
    assert _checkout_return_query(f"{learning}&learning_checkout=".encode()) == b""
    workshop = f"workshop_checkout={CHECKOUT}&Authority={FOREIGN}&Status=OK"
    assert _checkout_return_query(workshop.encode()) == (
        f"workshop_checkout={CHECKOUT}&status=OK".encode()
    )
    assert _checkout_return_query(f"{learning}&{workshop}".encode()) == b""
    marketplace = f"marketplace_checkout={CHECKOUT}&Authority={FOREIGN}&Status=NOK"
    assert _checkout_return_query(marketplace.encode()) == (
        f"marketplace_checkout={CHECKOUT}&status=NOK".encode()
    )
    assert _checkout_return_query(f"{workshop}&{marketplace}".encode()) == b""


@pytest.mark.parametrize("prelaunch", [True, False])
@override_settings(
    MOCK_STAGING=False, ZARINPAL_LIVE_MERCHANT_ID="test", ZARINPAL_SANDBOX_MERCHANT_ID="test"
)
def test_callback_sanitizes_asgi_scope_before_return(prelaunch: bool) -> None:
    async def run() -> None:
        scope: HTTPScope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "scheme": "https",
            "method": "GET",
            "path": BROWSER_RETURN_PATH,
            "raw_path": BROWSER_RETURN_PATH.encode(),
            "query_string": f"checkout={CHECKOUT}&Authority={FOREIGN}&Status=OK".encode(),
            "headers": [(b"host", b"testserver")],
            "server": ("testserver", 443),
            "client": ("127.0.0.1", 1000),
            "root_path": "",
            "extensions": None,
        }
        delivered = asyncio.Event()
        messages: list[ASGISendEvent] = []

        async def receive() -> ASGIReceiveEvent:
            if not delivered.is_set():
                delivered.set()
                return {"type": "http.request", "body": b"", "more_body": False}
            await asyncio.Event().wait()
            return {"type": "http.disconnect"}

        async def send(message: ASGISendEvent) -> None:
            messages.append(message)

        await application(scope, receive, send)
        first = messages[0]
        assert first["type"] == "http.response.start" and first["status"] == 303
        headers = {name.lower(): value for name, value in first["headers"]}
        assert headers[b"location"] == f"/#bookings/checkout/{CHECKOUT}/return".encode()
        assert headers[b"cache-control"] == b"no-store"
        assert headers[b"referrer-policy"] == b"no-referrer"
        assert scope["query_string"] == f"checkout={CHECKOUT}&status=OK".encode()

    with override_settings(PRELAUNCH=prelaunch):
        asyncio.run(run())


@override_settings(PRELAUNCH=False, MOCK_STAGING=False, ZARINPAL_LIVE_MERCHANT_ID="test")
def test_unconfirmed_callback_leads_to_cancelled_view() -> None:
    callback = Client().get(BROWSER_RETURN_PATH, {"checkout": str(CHECKOUT), "status": "NOK"})
    assert callback.status_code == 303
    assert callback["Location"] == f"/#bookings/checkout/{CHECKOUT}/cancelled"
    assert Client().get(BROWSER_RETURN_PATH)["Location"] == "/#bookings"


@override_settings(PRELAUNCH=True, MOCK_STAGING=False, ZARINPAL_SANDBOX_MERCHANT_ID="test")
def test_sandbox_callback_only_routes_appointments() -> None:
    client = Client()
    response = client.get(BROWSER_RETURN_PATH, {"checkout": str(CHECKOUT), "status": "NOK"})
    assert response.status_code == 303
    assert response["Location"] == f"/#bookings/checkout/{CHECKOUT}/cancelled"
    assert response["Cache-Control"] == "no-store"
    other = client.get(BROWSER_RETURN_PATH, {"learning_checkout": str(CHECKOUT), "status": "OK"})
    assert other["Location"] == "/#bookings"
    with override_settings(MOCK_STAGING=True):
        disabled = client.get(BROWSER_RETURN_PATH, {"checkout": str(CHECKOUT), "status": "OK"})
        assert disabled["Location"] == "/#bookings"


@override_settings(PRELAUNCH=False, MOCK_STAGING=False, ZARINPAL_LIVE_MERCHANT_ID="test")
@pytest.mark.parametrize(
    ("key", "route"),
    [
        ("learning_checkout", "marketplace/learning-packs/purchases"),
        ("workshop_checkout", "workshops/payments"),
    ],
)
def test_product_callback_has_its_own_return_and_cancellation(key: str, route: str) -> None:
    client = Client()
    payload = {key: str(CHECKOUT)}
    for status, step in (("OK", "return"), ("NOK", "cancelled")):
        response = client.get(BROWSER_RETURN_PATH, payload | {"status": status})
        assert response.status_code == 303
        assert response["Location"] == f"/#{route}/{CHECKOUT}/{step}"
        assert response["Referrer-Policy"] == "no-referrer"
    assert client.get(BROWSER_RETURN_PATH, payload | {"checkout": str(CHECKOUT)})["Location"] == (
        "/#bookings"
    )
