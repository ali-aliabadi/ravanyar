"""Therapist-selected themes on confirmed notes, scoped to the session participants."""

import json
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.access import authorize, seal, unseal
from core.booking import CLOSES
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.exercises import booked_session
from core.models import Account, BookingStatus, NoteStatus, Purpose, Role, SessionNote


class Theme(StrEnum):
    EMOTIONS = "emotions"
    RELATIONSHIPS = "relationships"
    ROUTINE = "routine"
    SLEEP = "sleep"
    STUDY = "study"
    WORK = "work"


@dataclass(frozen=True)
class Recurrence:
    theme: Theme
    sessions: int


def _confirmed() -> QuerySet[SessionNote]:
    return (
        SessionNote.objects.select_related("booking__client")
        .defer(
            "transcript_ct", "summary_ct", "draft_follow_up_ct", "follow_up_ct", "treatment_plan_ct"
        )
        .filter(status=NoteStatus.CONFIRMED, booking__client__is_active=True)
    )


def _read(note: SessionNote, actor: Account) -> list[Theme]:
    if note.themes_ct is None:
        return []
    owner = note.booking.client
    grant = authorize(actor, owner, Purpose.SESSION_NOTE, resource=note.pk)
    payload = unseal(
        grant, owner, aad("core_sessionnote", "themes", note.pk), bytes(note.themes_ct)
    )
    return [Theme(code) for code in json.loads(payload)]


def read(actor: Account, booking_id: UUID) -> list[Theme]:
    records = _confirmed().filter(pk=booking_id)
    if actor.role == Role.CLIENT:
        records = records.filter(booking__client=actor)
    else:
        booked_session(actor, booking_id)
    note = records.first()
    if note is None:
        raise NotFoundError
    return _read(note, actor)


@transaction.atomic
def write(therapist: Account, booking_id: UUID, themes: list[Theme]) -> None:
    booking = booked_session(therapist, booking_id)
    accounts = (
        Account.objects.select_for_update()
        .filter(pk__in=(therapist.pk, booking.client_id), is_active=True)
        .order_by("pk")
    )
    if len(list(accounts)) != 2:
        raise NotFoundError
    booking = booked_session(therapist, booking_id)
    note = _confirmed().select_for_update(of=("self",)).filter(pk=booking.pk).first()
    if note is None:
        raise NotFoundError
    location = aad("core_sessionnote", "themes", note.pk)
    note.themes_ct = (
        seal(booking.client, location, json.dumps(sorted(set(themes))).encode()) if themes else None
    )
    note.save(update_fields=["themes_ct"])


def recurring(therapist: Account, booking_id: UUID) -> list[Recurrence]:
    target = booked_session(therapist, booking_id)
    cutoff = timezone.now() - CLOSES
    if target.slot.start_at <= cutoff:
        raise WrongStateError
    previous = (
        _confirmed()
        .filter(
            booking__client_id=target.client_id,
            booking__slot__therapist=therapist,
            booking__status=BookingStatus.BOOKED,
            booking__slot__start_at__lte=cutoff,
            booking__slot__start_at__lt=target.slot.start_at,
        )
        .order_by("-booking__slot__start_at", "-pk")[:5]
    )
    counts: Counter[Theme] = Counter()
    for note in previous:
        counts.update(set(_read(note, therapist)))
    return [Recurrence(theme, count) for theme, count in sorted(counts.items()) if count >= 2]
