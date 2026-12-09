"""Therapist availability and session booking (SPEC-0004). Services.

A booking says a person is in therapy: nothing returned to a therapist carries the client.
"""

from datetime import datetime, timedelta
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import (
    Case,
    CharField,
    Exists,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.utils import timezone

from core import rooms, zarinpal
from core.access import cancelled_paid_appointments, read_name
from core.errors import BadTimeError, NotFoundError, PaymentRequiredError, WrongStateError
from core.mentoring_schedule import overlapping
from core.models import (
    Account,
    Booking,
    BookingStatus,
    Checkout,
    CheckoutStatus,
    NoteStatus,
    Party,
    Purpose,
    Review,
    Role,
    SessionNote,
    Slot,
    TherapistProfile,
)
from core.verification import require_role

SESSION = timedelta(minutes=50)
OPENS = timedelta(minutes=10)  # SPEC-0005: the call opens this long before the start
CLOSES = SESSION + timedelta(minutes=10)  # and closes this long after it
LEAD = timedelta(hours=1)  # a client books at least this far ahead
HORIZON = timedelta(days=60)  # a therapist publishes at most this far ahead
MAX_WEEKS = 8
WEEK = timedelta(days=7)  # Iran has had no daylight saving since 2022: a week is 168 hours


def participant(account: Account, booking_id: UUID, *, lock: bool = False) -> tuple[Booking, Party]:
    own = Booking.objects.select_related("client", "slot__therapist").filter(pk=booking_id)
    if lock:
        own = own.select_for_update(of=("self",))
    if account.role == Role.CLIENT:
        found, party = own.filter(client=account).first(), Party.CLIENT
    elif account.role == Role.THERAPIST:
        found, party = own.filter(slot__therapist=account).first(), Party.THERAPIST
    else:
        raise NotFoundError
    if found is None:
        raise NotFoundError
    return found, party


def _active_booking() -> Exists:
    return Exists(Booking.objects.filter(slot=OuterRef("pk"), status=BookingStatus.BOOKED))


def active_checkouts() -> QuerySet[Checkout]:
    return Checkout.objects.filter(
        status=CheckoutStatus.PENDING, expires_at__gt=timezone.now(), client__is_active=True
    )


def bookable_slots() -> QuerySet[Slot]:
    return Slot.objects.filter(
        withdrawn_at=None,
        start_at__gte=timezone.now() + LEAD,
        therapist__is_active=True,
        therapist__therapist_profile__status=Review.APPROVED,
    ).exclude(_active_booking() | Exists(active_checkouts().filter(slot=OuterRef("pk"))))


def lock_slot(slot_id: UUID) -> Slot | None:
    return Slot.objects.select_for_update().filter(pk=slot_id).first()


def is_bookable(slot: Slot) -> bool:
    return bookable_slots().filter(pk=slot.pk).exists()


def lock_approved_schedule(therapist: Account) -> None:
    """Serialize academic confirmations and clinical slot changes that add time commitments."""
    require_role(therapist, Role.THERAPIST)
    profile = TherapistProfile.objects.select_for_update().filter(account=therapist).first()
    if profile is None or profile.status != Review.APPROVED:
        raise WrongStateError


def _fits(therapist: Account, start_at: datetime) -> bool:
    now = timezone.now()
    near = Slot.objects.filter(
        therapist=therapist,
        withdrawn_at=None,
        start_at__gt=start_at - SESSION,
        start_at__lt=start_at + SESSION,
    )
    academic = overlapping(start_at, start_at + SESSION).filter(mentor=therapist)
    return now < start_at <= now + HORIZON and not near.exists() and not academic.exists()


@transaction.atomic
def add_slot(therapist: Account, start_at: datetime) -> Slot:
    lock_approved_schedule(therapist)
    if not _fits(therapist, start_at):
        raise BadTimeError
    return Slot.objects.create(therapist=therapist, start_at=start_at)


@transaction.atomic
def add_weekly(therapist: Account, start_at: datetime, weeks: int) -> tuple[list[Slot], int]:
    """The same time on each of `weeks` weeks. A week that overlaps or passes the horizon is
    skipped and counted; nothing fitting at all is a bad time."""
    lock_approved_schedule(therapist)
    if not 1 <= weeks <= MAX_WEEKS:
        raise BadTimeError
    made = []
    for start in (start_at + i * WEEK for i in range(weeks)):
        if _fits(therapist, start):
            made.append(Slot.objects.create(therapist=therapist, start_at=start))
    if not made:
        raise BadTimeError
    return made, weeks - len(made)


@transaction.atomic
def remove_slot(therapist: Account, slot_id: UUID) -> None:
    require_role(therapist, Role.THERAPIST)
    slot = (
        Slot.objects.select_for_update()
        .filter(pk=slot_id, therapist=therapist, withdrawn_at=None)
        .first()
    )
    if slot is None:
        raise NotFoundError
    if (
        slot.bookings.filter(status=BookingStatus.BOOKED).exists()
        or active_checkouts().filter(slot=slot).exists()
    ):
        raise WrongStateError  # cancel the session instead
    slot.withdrawn_at = timezone.now()
    slot.save(update_fields=["withdrawn_at"])


def book(client: Account, slot_id: UUID) -> Booking:
    require_role(client, Role.CLIENT)
    if zarinpal.enabled() or zarinpal.live_enabled():
        raise PaymentRequiredError
    try:
        with transaction.atomic():
            slot = lock_slot(slot_id)
            if slot is None:
                raise NotFoundError
            if not is_bookable(slot):
                raise WrongStateError
            return Booking.objects.create(slot=slot, client=client)
    except IntegrityError:  # another client's booking committed first
        raise WrongStateError from None


def move(client: Account, booking_id: UUID, slot_id: UUID) -> Booking:
    """Book the new slot and release the old one, or neither: the old time is never lost."""
    require_role(client, Role.CLIENT)
    try:
        with transaction.atomic():
            old = (
                Booking.objects.select_for_update(of=("self",))
                .select_related("slot")
                .filter(pk=booking_id, client=client)
                .first()
            )
            if old is None:
                raise NotFoundError
            if old.status != BookingStatus.BOOKED or old.slot.start_at <= timezone.now():
                raise WrongStateError
            slot = lock_slot(slot_id)
            if slot is None or slot.therapist_id != old.slot.therapist_id or not is_bookable(slot):
                raise WrongStateError
            old.status, old.cancelled_by = BookingStatus.MOVED, Party.CLIENT
            old.cancelled_at = timezone.now()
            old.save(update_fields=["status", "cancelled_by", "cancelled_at"])
            rooms.close_after_commit(old.pk)
            replacement = Booking.objects.create(slot=slot, client=client)
            Checkout.objects.filter(
                client=client, booking=old, status=CheckoutStatus.BOOKED
            ).update(booking=replacement)
            return replacement
    except IntegrityError:  # another client took the new slot first
        raise WrongStateError from None


def _cancel(booking: Booking, by: Party) -> None:
    booking.status, booking.cancelled_by = BookingStatus.CANCELLED, by
    booking.cancelled_at = timezone.now()
    booking.save(update_fields=["status", "cancelled_by", "cancelled_at"])
    rooms.close_after_commit(booking.pk)


@transaction.atomic
def cancel_as_client(client: Account, booking_id: UUID) -> Booking:
    """The slot opens again by itself: it has no active booking left."""
    require_role(client, Role.CLIENT)
    booking = (
        Booking.objects.select_for_update(of=("self",))
        .select_related("slot__therapist__therapist_profile")
        .filter(pk=booking_id, client=client)
        .first()
    )
    if booking is None:
        raise NotFoundError
    if booking.status != BookingStatus.BOOKED or booking.slot.start_at <= timezone.now():
        raise WrongStateError
    _cancel(booking, Party.CLIENT)
    return booking


@transaction.atomic
def cancel_as_therapist(therapist: Account, slot_id: UUID) -> Slot:
    """The therapist is not free after all: the slot is withdrawn, not offered again."""
    require_role(therapist, Role.THERAPIST)
    slot = (
        Slot.objects.select_for_update()
        .filter(pk=slot_id, therapist=therapist, withdrawn_at=None)
        .first()
    )
    if slot is None:
        raise NotFoundError
    booking = slot.bookings.filter(status=BookingStatus.BOOKED).first()
    if booking is None or slot.start_at <= timezone.now():
        raise WrongStateError
    _cancel(booking, Party.THERAPIST)
    slot.withdrawn_at = timezone.now()
    slot.save(update_fields=["withdrawn_at"])
    return my_slots(therapist).get(pk=slot.pk)


def my_bookings(client: Account) -> QuerySet[Booking]:
    require_role(client, Role.CLIENT)
    confirmed = SessionNote.objects.filter(booking=OuterRef("pk"), status=NoteStatus.CONFIRMED)
    refundable = cancelled_paid_appointments().filter(booking_id=OuterRef("pk"), client=client)
    return (
        Booking.objects.filter(client=client)
        .select_related("slot__therapist__therapist_profile")
        .annotate(
            summary=Exists(confirmed), refund_receipt_id=Subquery(refundable.values("pk")[:1])
        )
        .order_by("-slot__start_at")
    )


def recent_changes(therapist: Account) -> QuerySet[Booking]:
    require_role(therapist, Role.THERAPIST)
    now = timezone.now()
    return (
        Booking.objects.filter(
            slot__therapist=therapist,
            slot__therapist__is_active=True,
            slot__therapist__therapist_profile__status=Review.APPROVED,
            status__in=(BookingStatus.CANCELLED, BookingStatus.MOVED),
            cancelled_at__gt=now - WEEK,
            cancelled_at__lte=now,
        )
        .select_related("slot")
        .only("status", "cancelled_at", "slot__start_at")
        .order_by("-cancelled_at", "-id")[:30]
    )


def my_slots(therapist: Account) -> QuerySet[Slot]:
    """Upcoming slots, and ones whose call is still open (SPEC-0005), with their state; a
    withdrawn one shows only if a session was cancelled. Never who booked."""
    require_role(therapist, Role.THERAPIST)
    had_booking = Exists(Booking.objects.filter(slot=OuterRef("pk")))
    active = Booking.objects.filter(slot=OuterRef("pk"), status=BookingStatus.BOOKED)
    return (
        Slot.objects.filter(therapist=therapist, start_at__gte=timezone.now() - CLOSES)
        .filter(Q(withdrawn_at=None) | Q(had_booking))
        .annotate(
            booking_id=Subquery(active.values("pk")[:1]),
            state=Case(
                When(_active_booking(), then=Value("booked")),
                When(withdrawn_at__isnull=False, then=Value("cancelled")),
                default=Value("open"),
                output_field=CharField(),
            ),
        )
        .order_by("start_at")
    )


def client_names(therapist: Account, slots: list[Slot]) -> dict[UUID, str]:
    """First names of the clients booked into these slots, each read access-logged. A client
    who gave no name is not read and not logged."""
    booked = Booking.objects.filter(
        slot__in=[s.pk for s in slots], slot__therapist=therapist, status=BookingStatus.BOOKED
    ).select_related("client")
    names = {b.slot_id: read_name(therapist, b.client, Purpose.BOOKING) for b in booked}
    return {slot_id: name for slot_id, name in names.items() if name}


def forget(account: Account) -> None:
    """Account deletion: future sessions on either side are cancelled, the slots withdrawn."""
    now = timezone.now()
    own = Booking.objects.filter(
        Q(client=account) | Q(slot__therapist=account),
        status=BookingStatus.BOOKED,
    )
    active = own.filter(slot__start_at__lte=now + OPENS, slot__start_at__gt=now - CLOSES)
    for identity in (
        active.select_for_update(of=("self",)).order_by("pk").values_list("pk", flat=True)
    ):
        rooms.close_after_commit(identity)
    own.filter(slot__start_at__gt=now).update(
        status=BookingStatus.CANCELLED, cancelled_by=Party.SYSTEM, cancelled_at=now
    )
    Slot.objects.filter(therapist=account, withdrawn_at=None, start_at__gt=now).update(
        withdrawn_at=now
    )
