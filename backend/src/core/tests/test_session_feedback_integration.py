from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import seal
from core.crypto import aad
from core.models import AccessLog, Booking, Purpose, SessionFeedback, Slot
from core.tests.conftest import bearer, make_phone
from core.tests.test_call_integration import get, session

pytestmark = [pytest.mark.integration, pytest.mark.django_db]
JSON = "application/json"


def test_session_feedback_is_private_and_requires_an_ended_booking(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 618, timedelta(hours=2))
    other = sign_in(make_phone(620))
    path = f"/api/me/bookings/{identity}/feedback"
    app = Client()
    assert get(path, client).status_code == 409
    assert app.put(path, {"score": 3}, JSON, **bearer(client)).status_code == 409
    booking = Booking.objects.get(pk=identity)
    Slot.objects.filter(pk=booking.slot_id).update(start_at=timezone.now() - timedelta(hours=2))
    assert get(path, client).json() == {"score": None}
    assert get(path, other).status_code == 404
    assert get(path, therapist).status_code == 403
    assert app.put(path, {"score": True}, JSON, **bearer(client)).status_code == 422
    assert app.put(path, {"score": 6}, JSON, **bearer(client)).status_code == 422
    for score in (2, 2, 5):
        saved = app.put(path, {"score": score}, JSON, **bearer(client))
        assert saved.status_code == 204 and saved["Cache-Control"] == "no-store"
        result = get(path, client)
        assert result.json() == {"score": score} and result["Cache-Control"] == "no-store"
    stored = SessionFeedback.objects.get(booking_id=identity)
    assert bytes(stored.score_ct) != b"5"
    assert AccessLog.objects.filter(
        purpose=Purpose.SESSION_FEEDBACK, actor_id=booking.client_id
    ).exists()
    assert app.delete(path, **bearer(other)).status_code == 404
    assert app.delete(path, **bearer(client)).status_code == 204
    assert get(path, client).json() == {"score": None}
    assert app.put(path, {"score": 3}, JSON, **bearer(client)).status_code == 204
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not SessionFeedback.objects.exists()


def test_session_feedback_accepts_optional_dimensions_and_legacy_data(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 740, timedelta(hours=-2))
    path = f"/api/me/bookings/{identity}/feedback"
    app = Client()
    booking = Booking.objects.get(pk=identity)
    SessionFeedback.objects.create(
        booking=booking,
        score_ct=seal(booking.client, aad("core_sessionfeedback", "score", booking.pk), b"3"),
    )
    assert get(path, client).json() == {"score": 3}
    saved = {"score": 5, "punctuality": 4, "booking_ease": 3, "communication": 5}
    assert app.put(path, saved | {"punctuality": True}, JSON, **bearer(client)).status_code == 422
    assert app.put(path, saved, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json() == saved
    assert get(path, therapist).status_code == 403
    assert app.put(path, {"score": 4}, JSON, **bearer(client)).status_code == 204
    assert get(path, client).json() == saved | {"score": 4}
    assert (
        app.put(path, {"score": 4, "booking_ease": None}, JSON, **bearer(client)).status_code == 204
    )
    assert get(path, client).json() == {"score": 4, "punctuality": 4, "communication": 5}
    assert b"punctuality" not in bytes(SessionFeedback.objects.get(booking=booking).score_ct)


def test_session_feedback_shares_only_the_exact_rating_the_client_confirmed(
    sign_in: Callable[..., str],
) -> None:
    therapist, client, identity = session(sign_in, 852, timedelta(hours=-2))
    other = sign_in(make_phone(854), role="therapist")
    path = f"/api/me/bookings/{identity}/feedback"
    share = f"{path}/share"
    recipient = f"/api/therapist/bookings/{identity}/shared-feedback"
    inbox = "/api/therapist/shared-feedback"
    app = Client()
    assert get(recipient, therapist).status_code == 404
    assert get(recipient, client).status_code == 403
    assert get(inbox, client).status_code == 403
    assert get(inbox, therapist).json()["items"] == []
    assert app.put(path, {"score": 4}, JSON, **bearer(client)).status_code == 204
    ready = get(share, client).json()
    approval = {key: ready[key] for key in ("version", "revision")}
    assert ready["ratings"]["score"] == 4
    assert get(recipient, therapist).status_code == 404
    assert app.put(share, approval, JSON, **bearer(therapist)).status_code == 403
    outdated = app.put(share, approval | {"version": "old"}, JSON, **bearer(client))
    assert outdated.status_code == 422 and outdated.json() == {"detail": "outdated_version"}
    assert app.put(share, approval, JSON, **bearer(client)).status_code == 204
    assert app.put(path, {"score": 4}, JSON, **bearer(client)).status_code == 204
    pending = get(inbox, therapist)
    assert pending["Cache-Control"] == "no-store"
    (row,) = pending.json()["items"]
    assert set(row) == {"booking_id", "appointment_at", "acknowledged_at"}
    assert row["booking_id"] == identity and row["acknowledged_at"] is None
    assert get(inbox, other).json()["items"] == []
    received = get(recipient, therapist)
    assert received["Cache-Control"] == "no-store" and received.json()["score"] == 4
    acknowledgment = f"{recipient}/acknowledge"
    grant = {"grant_revision": received.json()["grant_revision"]}
    assert app.put(acknowledgment, grant, JSON, **bearer(other)).status_code == 404
    assert app.put(acknowledgment, grant, JSON, **bearer(therapist)).status_code == 204
    acknowledged_at = get(share, client).json()["acknowledged_at"]
    assert acknowledged_at is not None
    assert get(inbox, therapist).json()["items"] == []
    assert get(f"{inbox}?pending_only=false", therapist).json()["items"] == [
        row | {"acknowledged_at": acknowledged_at}
    ]
    assert app.put(acknowledgment, grant, JSON, **bearer(therapist)).status_code == 204
    assert get(share, client).json()["acknowledged_at"] == acknowledged_at
    assert get(recipient, other).status_code == 404
    assert AccessLog.objects.filter(purpose=Purpose.SHARED_SESSION_FEEDBACK).exists()
    assert app.put(path, {"score": 2}, JSON, **bearer(client)).status_code == 204
    assert get(recipient, therapist).status_code == 404
    assert get(f"{inbox}?pending_only=false", therapist).json()["items"] == []
    stale = app.put(share, approval, JSON, **bearer(client))
    assert stale.status_code == 422 and stale.json() == {"detail": "outdated_version"}
    current = get(share, client).json()
    assert current["ratings"]["score"] == 2 and current["active"] is False
    assert current["acknowledged_at"] is None
    newer = {key: current[key] for key in ("version", "revision")}
    assert app.put(share, newer, JSON, **bearer(client)).status_code == 204
    assert get(recipient, therapist).json()["score"] == 2
    assert app.put(acknowledgment, grant, JSON, **bearer(therapist)).status_code == 422
    assert get(share, client).json()["acknowledged_at"] is None
    assert app.delete(share, **bearer(client)).status_code == 204
    assert get(recipient, therapist).status_code == 404
    assert get(inbox, therapist).json()["items"] == []
    assert app.put(share, newer, JSON, **bearer(client)).status_code == 422
    assert get(path, client).json() == {"score": 2}


def test_private_reply_belongs_to_the_current_feedback_share(sign_in: Callable[..., str]) -> None:
    therapist, client, identity = session(sign_in, 871, timedelta(hours=-2))
    other, outsider, _ = session(sign_in, 873, timedelta(hours=-2))
    path = f"/api/me/bookings/{identity}/feedback"
    share = f"{path}/share"
    recipient = f"/api/therapist/bookings/{identity}/shared-feedback"
    reply = f"{recipient}/reply"
    app = Client()

    def put(route: str, who: str, payload: dict[str, object]) -> int:
        return app.put(route, payload, JSON, **bearer(who)).status_code

    def grant() -> str:
        state = get(share, client).json()
        assert put(share, client, {key: state[key] for key in ("version", "revision")}) == 204
        return str(get(recipient, therapist).json()["grant_revision"])

    assert put(path, client, {"score": 4}) == 204
    assert put(reply, therapist, {"grant_revision": "0" * 64, "reply": "Draft"}) == 404
    revision = grant()
    text = "Synthetic private response"
    payload: dict[str, object] = {"grant_revision": revision, "reply": text}
    assert put(reply, other, payload) == 404
    assert put(reply, client, payload) == 403
    assert put(reply, therapist, payload | {"reply": " "}) == 422
    assert put(reply, therapist, payload | {"reply": "x" * 1201}) == 422
    assert put(reply, therapist, payload) == 204
    client_view = get(share, client)
    assert client_view["Cache-Control"] == "no-store"
    assert client_view.json()["reply"] == text and client_view.json()["acknowledged_at"]
    assert get(recipient, therapist).json()["reply"] == text
    assert get(recipient, other).status_code == 404
    assert get(share, outsider).status_code == 404
    assert "reply" not in get(path, client).json()
    stored = SessionFeedback.objects.get(booking_id=identity).reply_ct
    assert stored is not None and text.encode() not in bytes(stored)

    assert put(reply, therapist, payload | {"reply": "Replacement"}) == 204
    assert get(share, client).json()["reply"] == "Replacement"
    assert put(reply, therapist, payload | {"reply": None}) == 204
    assert get(share, client).json()["reply"] is None
    assert put(reply, therapist, payload) == 204
    assert app.delete(share, **bearer(client)).status_code == 204
    assert SessionFeedback.objects.get(booking_id=identity).reply_ct is None
    assert get(share, client).json()["reply"] is None
    next_revision = grant()
    assert put(reply, therapist, payload) == 422
    assert put(reply, therapist, payload | {"grant_revision": next_revision}) == 204
    assert put(path, client, {"score": 3}) == 204
    assert SessionFeedback.objects.get(booking_id=identity).reply_ct is None
    assert get(share, client).json()["reply"] is None
