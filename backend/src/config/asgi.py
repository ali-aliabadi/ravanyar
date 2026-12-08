import os
from typing import cast
from urllib.parse import parse_qs, urlencode
from uuid import UUID

from asgiref.typing import ASGI3Application, ASGIReceiveCallable, ASGISendCallable, Scope
from django.core.asgi import get_asgi_application

from core.zarinpal import LIVE_RETURN_PATH

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
django_application = cast(ASGI3Application, get_asgi_application())


def _checkout_return_query(raw: bytes) -> bytes:
    if len(raw) > 2048:
        return b""
    try:
        query = parse_qs(raw.decode("ascii"), max_num_fields=16)
        identities = query.get("checkout", [])
        if len(identities) != 1:
            return b""
        result = {"checkout": str(UUID(identities[0]))}
    except ValueError:
        return b""
    status = query.get("Status")
    if status in (["OK"], ["NOK"]):
        result["status"] = status[0]
    return urlencode(result).encode("ascii")


async def application(scope: Scope, receive: ASGIReceiveCallable, send: ASGISendCallable) -> None:
    if scope["type"] == "http" and scope["path"].rstrip("/") == LIVE_RETURN_PATH:
        # Uvicorn reads this scope when it writes the HTTP response access log.
        scope["query_string"] = _checkout_return_query(scope["query_string"])
    await django_application(scope, receive, send)
