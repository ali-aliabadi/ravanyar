"""Non-clinical meeting inquiries between a learner and a listed mentor."""

from datetime import datetime, timedelta
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from core import mentoring
from core.errors import BadTimeError, NotFoundError, WrongStateError
from core.models import Account, MentoringTopic, MentorRequest, MentorRequestStatus, Role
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
    if request.status != MentorRequestStatus.ACCEPTED:
        raise WrongStateError
    if start is not None:
        _listed(mentor.pk, MentoringTopic(request.topic))
        now = timezone.now()
        if not now < start <= now + timedelta(days=60):
            raise BadTimeError
    request.proposed_start = start
    request.save(update_fields=["proposed_start"])


@transaction.atomic
def withdraw(learner: Account, identity: UUID) -> None:
    request = _locked(sent(learner), identity)
    if request.status == MentorRequestStatus.WITHDRAWN:
        return
    if request.status not in OPEN:
        raise WrongStateError
    request.status = MentorRequestStatus.WITHDRAWN
    request.proposed_start = None
    request.save(update_fields=["status", "proposed_start"])


def forget(account: Account) -> None:
    MentorRequest.objects.filter(Q(learner=account) | Q(mentor=account)).delete()
