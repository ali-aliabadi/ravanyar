"""Non-clinical meeting inquiries between a learner and a listed mentor."""

from datetime import datetime, timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from core import booking, mentoring, mentoring_schedule
from core.calendar_files import private_event
from core.crypto import blind_index
from core.errors import BadTimeError, NotFoundError, WrongStateError
from core.models import Account, MentoringTopic, MentorRequest, MentorRequestStatus, Role, Slot
from core.verification import require_role

OPEN = (MentorRequestStatus.PENDING, MentorRequestStatus.ACCEPTED)


def _listed(mentor_id: UUID, topic: MentoringTopic) -> None:
    if not mentoring.browse(topic).filter(pk=mentor_id).exists():
        raise NotFoundError


@transaction.atomic
def send(learner: Account, mentor_id: UUID, topic: MentoringTopic) -> UUID:
    require_role(learner, Role.CLIENT)
    locked = set(
        Account.objects.select_for_update()
        .filter(pk__in=(learner.pk, mentor_id), is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if len(locked) != 2:
        raise NotFoundError
    _listed(mentor_id, topic)
    request, _ = MentorRequest.objects.select_for_update().get_or_create(
        learner=learner, mentor_id=mentor_id, status__in=OPEN, defaults={"topic": topic}
    )
    if request.topic != topic:
        raise WrongStateError
    return request.pk


def sent(learner: Account) -> QuerySet[MentorRequest]:
    require_role(learner, Role.CLIENT)
    return (
        MentorRequest.objects.filter(learner=learner, learner__is_active=True)
        .select_related("mentor__therapist_profile")
        .order_by("-created_at", "-id")
    )


def received(mentor: Account) -> QuerySet[MentorRequest]:
    require_role(mentor, Role.THERAPIST)
    return MentorRequest.objects.filter(mentor=mentor, mentor__is_active=True).order_by(
        "-created_at", "-id"
    )


def calendar(account: Account, identity: UUID) -> str:
    if account.role == Role.CLIENT:
        rows = sent(account)
    elif account.role == Role.THERAPIST:
        rows = received(account)
    else:
        raise NotFoundError
    session = rows.filter(pk=identity).values_list("proposed_start", "confirmed_at").first()
    if session is None:
        raise NotFoundError
    start, confirmed = session
    if start is None or confirmed is None or start <= timezone.now():
        raise WrongStateError
    event_key = blind_index(f"academic-calendar:{account.pk}:{identity}:{confirmed.isoformat()}")
    return private_event(
        uid=f"{event_key[:32]}@calendar.invalid",
        summary="Study session",
        product="Study Calendar",
        created=confirmed,
        start=start,
        end=start + mentoring_schedule.ACADEMIC_SESSION,
        reminder_minutes=30,
    )


def _locked(rows: QuerySet[MentorRequest], identity: UUID) -> MentorRequest:
    request = rows.select_for_update(of=("self",)).filter(pk=identity).first()
    if request is None:
        raise NotFoundError
    return request


@transaction.atomic
def reply(mentor: Account, identity: UUID, accepted: bool) -> None:
    inbox = received(mentor)
    if not Account.objects.select_for_update().filter(pk=mentor.pk, is_active=True).exists():
        raise NotFoundError
    request = _locked(inbox, identity)
    next_status = MentorRequestStatus.ACCEPTED if accepted else MentorRequestStatus.DECLINED
    if request.status == next_status:
        return
    if request.status != MentorRequestStatus.PENDING:
        raise WrongStateError
    if accepted:
        _listed(mentor.pk, MentoringTopic(request.topic))
    request.status = next_status
    request.save(update_fields=["status"])


@transaction.atomic
def propose(mentor: Account, identity: UUID, start: datetime | None) -> None:
    inbox = received(mentor)
    if not Account.objects.select_for_update().filter(pk=mentor.pk, is_active=True).exists():
        raise NotFoundError
    request = _locked(inbox, identity)
    if request.status != MentorRequestStatus.ACCEPTED or request.confirmed_at is not None:
        raise WrongStateError
    if start is not None:
        _listed(mentor.pk, MentoringTopic(request.topic))
        now = timezone.now()
        if not now < start <= now + timedelta(days=60):
            raise BadTimeError
    request.proposed_start = start
    request.save(update_fields=["proposed_start"])


@transaction.atomic
def confirm(learner: Account, identity: UUID, start: datetime) -> None:
    outbox = sent(learner)
    mentor_id = outbox.filter(pk=identity).values_list("mentor_id", flat=True).first()
    if mentor_id is None:
        raise NotFoundError
    participants = list(
        Account.objects.select_for_update(no_key=True)
        .filter(pk__in=(learner.pk, mentor_id), is_active=True)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    if len(participants) != 2:
        raise NotFoundError
    request = _locked(outbox, identity)
    if request.status != MentorRequestStatus.ACCEPTED or request.proposed_start != start:
        raise WrongStateError
    if request.confirmed_at is not None:
        return
    booking.lock_approved_schedule(request.mentor)
    _listed(mentor_id, MentoringTopic(request.topic))
    now = timezone.now()
    end = start + mentoring_schedule.ACADEMIC_SESSION
    clinical_slots = Slot.objects.filter(
        therapist_id=mentor_id,
        withdrawn_at=None,
        start_at__gt=start - booking.SESSION,
        start_at__lt=end,
    )
    academic_slots = mentoring_schedule.overlapping(start, end).filter(
        Q(mentor_id=mentor_id) | Q(learner=learner)
    )
    if start <= now or clinical_slots.exists() or academic_slots.exists():
        raise BadTimeError
    request.confirmed_at = now
    request.save(update_fields=["confirmed_at"])


@transaction.atomic
def cancel_confirmation(mentor: Account, identity: UUID, start: datetime) -> None:
    request = _locked(received(mentor), identity)
    if request.confirmed_at is None:
        return
    if request.proposed_start != start:
        raise WrongStateError
    request.proposed_start = None
    request.confirmed_at = None
    request.save(update_fields=["proposed_start", "confirmed_at"])


@transaction.atomic
def withdraw(learner: Account, identity: UUID) -> None:
    request = _locked(sent(learner), identity)
    if request.status == MentorRequestStatus.WITHDRAWN:
        return
    if request.status not in OPEN:
        raise WrongStateError
    request.status = MentorRequestStatus.WITHDRAWN
    request.proposed_start = None
    request.confirmed_at = None
    request.save(update_fields=["status", "proposed_start", "confirmed_at"])


def forget(account: Account) -> None:
    MentorRequest.objects.filter(Q(learner=account) | Q(mentor=account)).delete()
