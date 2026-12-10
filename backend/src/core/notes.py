"""SPEC-0005: a session's AI transcript and summary. Services.

Clinical data (AGENTS.md §1.4): sealed under the client's data key, read through `authorize`,
never logged. The therapist confirms a draft before the client sees it (§1.7).
"""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from core import session_consent
from core.access import authorize, seal, unseal
from core.booking import CLOSES, OPENS
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import (
    Account,
    Booking,
    BookingStatus,
    NoteStatus,
    Purpose,
    Review,
    Role,
    SessionNote,
    SessionNoteChange,
    VideoRoom,
)
from core.verification import require_role

KEEP_UNCONFIRMED = timedelta(days=14)
MISSING = "[بخشی از جلسه ثبت نشد]"  # a piece Gemini could not turn into text
VISIBLE_NOTES = (NoteStatus.DRAFTED, NoteStatus.CONFIRMED)


@dataclass(frozen=True)
class NoteContents:
    status: str
    summary: str
    transcript: str = ""
    follow_up: str | None = None
    demo: bool = False
    treatment_plan: str | None = None
    draft_follow_up: str | None = None


def _where(booking_id: UUID, column: str) -> bytes:
    return aad("core_sessionnote", column, booking_id)


def assisted(booking: Booking) -> bool:
    """The assistant may listen if both participants agreed to this booking."""
    return session_consent.synthetic_booking(booking) and (
        booking.status == BookingStatus.BOOKED and session_consent.both_enabled(booking)
    )


def rooms_to_join() -> list[Booking]:
    """Booked sessions whose call is open, with both consents, and not already summarised."""
    now = timezone.now()
    allocated = VideoRoom.objects.filter(pk=OuterRef("pk"), closed_at=None, closes_at__gt=now)
    open_now = (
        Booking.objects.filter(
            Exists(allocated),
            status=BookingStatus.BOOKED,
            slot__start_at__lte=now + OPENS,
            slot__start_at__gt=now - CLOSES,
        )
        .exclude(note__status__in=[*VISIBLE_NOTES, NoteStatus.DISCARDED])
        .select_related("client", "slot__therapist")
    )
    return [b for b in open_now if assisted(b)]


def start(booking_id: UUID) -> None:
    SessionNote.objects.get_or_create(booking_id=booking_id)


@transaction.atomic
def append(booking_id: UUID, text: str) -> bool:
    """Add one piece of `[hh:mm:ss] speaker: text` lines. False when the note is gone (consent
    withdrawn) or no longer listening."""
    note = (
        SessionNote.objects.select_for_update(of=("self",))
        .select_related("booking__client")
        .filter(pk=booking_id, status=NoteStatus.LISTENING)
        .first()
    )
    if note is None:
        return False
    note.transcript_ct = [
        *note.transcript_ct,
        seal(note.booking.client, _where(booking_id, "transcript"), text.encode()),
    ]
    note.save(update_fields=["transcript_ct"])
    return True


def _transcript(note: SessionNote, grant_actor: Account) -> str:
    client = note.booking.client
    grant = authorize(grant_actor, client, Purpose.SESSION_NOTE)
    where = _where(note.pk, "transcript")
    pieces = (unseal(grant, client, where, bytes(p)).decode() for p in note.transcript_ct)
    # Each line starts [hh:mm:ss] on the session clock: sorting interleaves both speakers.
    return "\n".join(sorted(line for piece in pieces for line in piece.splitlines()))


def _summary(note: SessionNote, grant_actor: Account) -> str:
    client = note.booking.client
    if note.summary_ct is None:
        return ""
    grant = authorize(grant_actor, client, Purpose.SESSION_NOTE)
    return unseal(grant, client, _where(note.pk, "summary"), bytes(note.summary_ct)).decode()


def _read_section(
    note: SessionNote, actor: Account, column: str, ciphertext: bytes | memoryview | None
) -> str | None:
    if ciphertext is None:
        return None
    client = note.booking.client
    grant = authorize(actor, client, Purpose.SESSION_NOTE)
    return unseal(grant, client, _where(note.pk, column), bytes(ciphertext)).decode()


def _confirmed_section(
    note: SessionNote, actor: Account, column: str, ciphertext: bytes | memoryview | None
) -> str | None:
    if note.status != NoteStatus.CONFIRMED:
        return None
    return _read_section(note, actor, column, ciphertext)


def confirmed_follow_up(note: SessionNote, actor: Account) -> str | None:
    return _confirmed_section(note, actor, "follow_up", note.follow_up_ct)


def transcript_for_summary(booking_id: UUID) -> str:
    """The worker reads the whole transcript once, to draft; logged as the client's own data
    used for them, as reminders do (SPEC-0004)."""
    note = SessionNote.objects.select_related("booking__client").filter(pk=booking_id).first()
    if note is None:
        return ""
    return _transcript(note, note.booking.client)


def draft(booking_id: UUID, summary: str, *, draft_follow_up: str | None = None) -> None:
    note = SessionNote.objects.select_related("booking__client").filter(
        pk=booking_id, status=NoteStatus.LISTENING
    )
    found = note.first()
    if found is None:
        return
    owner = found.booking.client
    note.update(
        summary_ct=seal(owner, _where(booking_id, "summary"), summary.encode()),
        draft_follow_up_ct=seal(
            owner, _where(booking_id, "draft_follow_up"), draft_follow_up.encode()
        )
        if draft_follow_up
        else None,
        status=NoteStatus.DRAFTED,
        drafted_at=timezone.now(),
    )


def _therapists(therapist: Account) -> QuerySet[SessionNote]:
    require_role(therapist, Role.THERAPIST)
    return SessionNote.objects.select_related("booking__client", "booking__slot").filter(
        booking__slot__therapist=therapist,
        booking__slot__therapist__is_active=True,
        booking__slot__therapist__therapist_profile__status=Review.APPROVED,
        booking__client__is_active=True,
    )


def list_for_therapist(therapist: Account) -> QuerySet[SessionNote]:
    """Drafted and confirmed notes, newest session first. No content: nothing is read."""
    return (
        _therapists(therapist)
        .filter(status__in=VISIBLE_NOTES)
        .defer(
            "transcript_ct",
            "summary_ct",
            "draft_follow_up_ct",
            "follow_up_ct",
            "treatment_plan_ct",
            "themes_ct",
        )
        .order_by("-booking__slot__start_at")
    )


def for_therapist(therapist: Account, booking_id: UUID) -> NoteContents:
    note = _therapists(therapist).filter(pk=booking_id, status__in=VISIBLE_NOTES).first()
    if note is None:
        raise NotFoundError
    return NoteContents(
        note.status,
        _summary(note, therapist),
        _transcript(note, therapist),
        confirmed_follow_up(note, therapist),
        note.demo,
        treatment_plan=_confirmed_section(
            note, therapist, "treatment_plan", note.treatment_plan_ct
        ),
        draft_follow_up=_read_section(note, therapist, "draft_follow_up", note.draft_follow_up_ct)
        if note.status == NoteStatus.DRAFTED
        else None,
    )


@transaction.atomic
def confirm(
    therapist: Account,
    booking_id: UUID,
    summary: str,
    follow_up: str | None = None,
    *,
    treatment_plan: str | None = None,
) -> None:
    """The therapist's text becomes the summary both see; the transcript is deleted."""
    note = _therapists(therapist).select_for_update(of=("self",)).filter(pk=booking_id).first()
    if note is None or note.status == NoteStatus.DISCARDED:
        raise NotFoundError
    if note.status == NoteStatus.LISTENING:
        raise WrongStateError
    _confirm_summary(note, note.booking.client, summary, follow_up, treatment_plan)


def _confirm_summary(
    note: SessionNote,
    client: Account,
    summary: str,
    follow_up: str | None,
    treatment_plan: str | None,
) -> None:
    previous = note.confirmed_at if note.status == NoteStatus.CONFIRMED else None
    note.summary_ct = seal(client, _where(note.pk, "summary"), summary.encode())
    note.transcript_ct = []
    note.draft_follow_up_ct = None
    note.status, note.confirmed_at = NoteStatus.CONFIRMED, timezone.now()
    fields = ["summary_ct", "transcript_ct", "draft_follow_up_ct", "status", "confirmed_at", "demo"]
    if follow_up is not None:
        note.follow_up_ct = (
            seal(client, _where(note.pk, "follow_up"), follow_up.encode()) if follow_up else None
        )
        fields.append("follow_up_ct")
    if treatment_plan is not None:
        note.treatment_plan_ct = (
            seal(client, _where(note.pk, "treatment_plan"), treatment_plan.encode())
            if treatment_plan
            else None
        )
        fields.append("treatment_plan_ct")
    note.save(update_fields=fields)
    if previous is not None:
        SessionNoteChange.objects.create(
            note=note, previous_at=previous, changed_at=note.confirmed_at
        )


def _manual_appointments(therapist: Account) -> QuerySet[Booking]:
    require_role(therapist, Role.THERAPIST)
    return Booking.objects.filter(
        slot__therapist=therapist,
        slot__therapist__is_active=True,
        slot__therapist__therapist_profile__status=Review.APPROVED,
        client__is_active=True,
    ).select_related("slot")


def available_for_manual(therapist: Account) -> QuerySet[Booking]:
    return (
        _manual_appointments(therapist)
        .select_related("client", "slot__therapist")
        .annotate(has_note=Exists(SessionNote.objects.filter(pk=OuterRef("pk"))))
        .filter(status=BookingStatus.BOOKED, slot__start_at__lte=timezone.now() - CLOSES)
        .exclude(note__status__in=VISIBLE_NOTES)
        .order_by("-slot__start_at", "-id")[:30]
    )


def lock_finished_note_booking(therapist: Account, booking_id: UUID) -> tuple[Booking, Account]:
    bookings = _manual_appointments(therapist).filter(pk=booking_id)
    booking = bookings.first()
    if booking is None:
        raise NotFoundError
    owners = {
        account.pk: account
        for account in Account.objects.select_for_update()
        .filter(pk__in=[therapist.pk, booking.client_id], is_active=True)
        .order_by("pk")
    }
    booking = bookings.first()
    if booking is None or len(owners) != 2:
        raise NotFoundError
    if booking.status != BookingStatus.BOOKED or booking.slot.start_at > timezone.now() - CLOSES:
        raise WrongStateError
    return booking, owners[booking.client_id]


@transaction.atomic
def publish_manual(
    therapist: Account,
    booking_id: UUID,
    summary: str,
    follow_up: str | None = None,
    *,
    treatment_plan: str | None = None,
) -> None:
    booking, owner = lock_finished_note_booking(therapist, booking_id)
    note, _ = SessionNote.objects.select_for_update().get_or_create(booking=booking)
    if note.status in VISIBLE_NOTES:
        raise WrongStateError
    note.demo = False
    _confirm_summary(note, owner, summary, follow_up, treatment_plan)


def demo_eligible(booking: Booking) -> bool:
    return settings.PRELAUNCH and session_consent.allowlisted_pair(booking)


@transaction.atomic
def create_demo(therapist: Account, identity: UUID) -> None:
    booking, client = lock_finished_note_booking(therapist, identity)
    if not demo_eligible(booking):
        raise WrongStateError
    summary = "نمونهٔ ساختگی: مراجع و درمانگر برای هفتهٔ آینده یک زمان کوتاه برای تمرین تعیین کردند."
    quote = "جلسهٔ بعد دربارهٔ زمانی که برای تمرین پیدا کردید صحبت می‌کنیم."
    transcript = (
        "[00:00:03] مراجع نمونه: می‌خواهم تمرین را در زمانی کوتاه شروع کنم.\n"
        f"[00:00:08] درمانگر نمونه: {quote}"
    )
    _, created = SessionNote.objects.get_or_create(
        booking=booking,
        defaults={
            "status": NoteStatus.DRAFTED,
            "drafted_at": timezone.now(),
            "demo": True,
            "summary_ct": seal(client, _where(identity, "summary"), summary.encode()),
            "draft_follow_up_ct": seal(client, _where(identity, "draft_follow_up"), quote.encode()),
            "transcript_ct": [seal(client, _where(identity, "transcript"), transcript.encode())],
        },
    )
    if not created:
        raise WrongStateError


@transaction.atomic
def discard(therapist: Account, booking_id: UUID) -> None:
    note = _therapists(therapist).select_for_update(of=("self",)).filter(pk=booking_id).first()
    if note is None:
        raise NotFoundError
    if note.status == NoteStatus.DISCARDED:
        return
    if note.status != NoteStatus.DRAFTED:
        raise WrongStateError
    note.status = NoteStatus.DISCARDED
    note.summary_ct = None
    note.transcript_ct = []
    note.draft_follow_up_ct = None
    note.drafted_at = None
    note.save(
        update_fields=["status", "summary_ct", "transcript_ct", "draft_follow_up_ct", "drafted_at"]
    )


def for_client(client: Account, booking_id: UUID) -> NoteContents:
    require_role(client, Role.CLIENT)
    note = (
        SessionNote.objects.select_related("booking__client")
        .filter(pk=booking_id, booking__client=client, status=NoteStatus.CONFIRMED)
        .first()
    )
    if note is None:
        raise NotFoundError
    return NoteContents(
        note.status,
        _summary(note, client),
        follow_up=confirmed_follow_up(note, client),
        demo=note.demo,
        treatment_plan=_confirmed_section(note, client, "treatment_plan", note.treatment_plan_ct),
    )


def confirmed_for_referral(therapist: Account, booking_id: UUID) -> str:
    note = (
        _therapists(therapist)
        .defer(
            "transcript_ct", "draft_follow_up_ct", "follow_up_ct", "treatment_plan_ct", "themes_ct"
        )
        .filter(pk=booking_id, status=NoteStatus.CONFIRMED, demo=False)
        .first()
    )
    if note is None:
        raise NotFoundError
    return _summary(note, therapist)


def _unconfirmed() -> QuerySet[SessionNote]:
    return SessionNote.objects.exclude(status=NoteStatus.CONFIRMED)


def drop_unconfirmed(account: Account) -> None:
    """Consent withdrawn: what the assistant collected and nobody confirmed is deleted. The
    worker finds the note gone before its next piece, and leaves."""
    mine = Q(booking__client=account) | Q(booking__slot__therapist=account)
    _unconfirmed().exclude(status=NoteStatus.DISCARDED).filter(mine).delete()


def expire() -> int:
    """Drafts nobody confirmed within 14 days of the session are deleted."""
    old = timezone.now() - KEEP_UNCONFIRMED
    deleted, _ = _unconfirmed().filter(booking__slot__start_at__lt=old).delete()
    return deleted


def forget(account: Account) -> None:
    """Account deletion: notes of either side's sessions are deleted."""
    mine = Q(booking__client=account) | Q(booking__slot__therapist=account)
    SessionNote.objects.filter(mine).delete()
