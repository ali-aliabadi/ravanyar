import json
from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.access import seal
from core.crypto import aad, blind_index
from core.models import (
    AccessLog,
    Account,
    Booking,
    BookingStatus,
    NoteStatus,
    Purpose,
    SessionNote,
    Slot,
)
from core.tests.conftest import bearer, make_phone
from core.tests.test_booking_extras_integration import therapist
from core.tests.test_call_integration import get, post

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def account_at(phone: int) -> Account:
    return Account.objects.get(phone_index=blind_index(make_phone(phone)))


def appointment(
    owner: Account, clinician: Account, hours: int, status: BookingStatus = BookingStatus.BOOKED
) -> Booking:
    slot = Slot.objects.create(
        therapist=clinician, start_at=timezone.now() + timedelta(hours=hours)
    )
    return Booking.objects.create(client=owner, slot=slot, status=status)


def test_confirmed_topics_are_encrypted_and_participant_scoped(sign_in: Callable[..., str]) -> None:
    clinician, colleague = therapist(sign_in, 731), therapist(sign_in, 732)
    client, outsider = (sign_in(make_phone(number)) for number in (733, 734))
    owner = account_at(733)
    booking = appointment(owner, account_at(731), -4)
    note = f"/api/bookings/{booking.pk}/note"
    path = f"{note}/themes"
    app = Client()
    assert get(path, clinician).status_code == 404
    assert post(f"{note}/manual", clinician, {"summary": "یادداشت ساختگی"}).status_code == 204
    assert get(path, client).json() == {"themes": []}
    assert get(path, outsider).status_code == 404
    assert get(path, colleague).status_code == 404
    change = {"themes": ["sleep", "work", "sleep"]}
    assert app.put(path, change, "application/json", **bearer(client)).status_code == 403
    assert app.put(path, change, "application/json", **bearer(colleague)).status_code == 404
    assert app.put(path, change, "application/json", **bearer(clinician)).status_code == 204
    cipher = SessionNote.objects.get(pk=booking.pk).themes_ct
    assert cipher is not None and b"sleep" not in bytes(cipher) and b"work" not in bytes(cipher)
    for token in (clinician, client):
        result = get(path, token)
        assert result.status_code == 200 and result["Cache-Control"] == "no-store"
        assert result.json() == {"themes": ["sleep", "work"]}
    assert AccessLog.objects.filter(subject=owner, purpose=Purpose.SESSION_NOTE).count() == 2
    assert "themes" not in get(note, client).json()
    assert app.put(path, {"themes": []}, "application/json", **bearer(clinician)).status_code == 204
    assert get(path, client).json() == {"themes": []}
    assert app.delete("/api/me", **bearer(client)).status_code == 204
    assert not SessionNote.objects.filter(pk=booking.pk).exists()


def test_preparation_counts_recent_confirmed_topics_from_the_same_therapist(
    sign_in: Callable[..., str],
) -> None:
    clinician, colleague = therapist(sign_in, 735), therapist(sign_in, 736)
    client = sign_in(make_phone(737))
    owner = account_at(737)
    primary, other = account_at(735), account_at(736)
    target = appointment(owner, primary, 6)
    path = f"/api/therapist/bookings/{target.pk}/recurring-themes"

    def record(
        booking: Booking, topics: list[str], status: NoteStatus = NoteStatus.CONFIRMED
    ) -> None:
        content = (
            seal(owner, aad("core_sessionnote", "themes", booking.pk), json.dumps(topics).encode())
            if topics
            else None
        )
        SessionNote.objects.create(booking=booking, status=status, themes_ct=content)

    record(appointment(owner, primary, -3), ["sleep", "work"])
    record(appointment(owner, primary, -5), ["sleep", "sleep"])
    record(appointment(owner, primary, -8), ["work", "emotions"])
    record(appointment(owner, primary, -9), [])
    record(appointment(owner, primary, -12), [])
    record(appointment(owner, primary, -20), ["emotions"])
    record(appointment(owner, other, -2), ["emotions"])
    record(appointment(owner, primary, -4), ["emotions"], NoteStatus.DRAFTED)
    record(appointment(owner, primary, -6, BookingStatus.CANCELLED), ["emotions"])
    record(appointment(owner, primary, 2), ["emotions"])
    assert get(path, client).status_code == 403
    assert get(path, colleague).status_code == 404
    result = get(path, clinician)
    assert result.status_code == 200 and result["Cache-Control"] == "no-store"
    assert result.json() == [{"theme": "sleep", "sessions": 2}, {"theme": "work", "sessions": 2}]
    assert AccessLog.objects.filter(subject=owner, purpose=Purpose.SESSION_NOTE).count() == 3
