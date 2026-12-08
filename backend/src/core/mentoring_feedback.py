"""A structured educational follow-up given by the mentor to their learner."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import mentoring_requests
from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, MentorRequest, Purpose, Review, Role
from core.verification import require_role


class NextStep(StrEnum):
    PRACTICE = "practice"
    REVIEW_MATERIAL = "review_material"
    OBJECTIVE_MET = "objective_met"


@dataclass(frozen=True)
class Feedback:
    next_step: NextStep | None = None
    published_at: datetime | None = None


def _scoped(actor: Account) -> QuerySet[MentorRequest]:
    rows = mentoring_requests.participant_rows(actor).filter(
        learner__is_active=True, mentor__is_active=True
    )
    if actor.role == Role.THERAPIST:
        rows = rows.filter(mentor__therapist_profile__status=Review.APPROVED)
    return rows.select_related("learner")


def _session(row: MentorRequest | None) -> MentorRequest:
    if row is None:
        raise NotFoundError
    if not mentoring_requests.scheduled_end_has_passed(row):
        raise WrongStateError
    return row


def _location(row: MentorRequest) -> bytes:
    return aad("core_mentorrequest", "feedback", row.pk)


def read(actor: Account, identity: UUID) -> Feedback:
    row = _session(_scoped(actor).filter(pk=identity).first())
    if row.feedback_ct is None:
        return Feedback()
    grant = authorize(actor, row.learner, Purpose.MENTOR_FEEDBACK, resource=row.pk)
    plain = unseal(grant, row.learner, _location(row), bytes(row.feedback_ct)).decode()
    return Feedback(NextStep(plain), row.feedback_published_at)


@transaction.atomic
def write(actor: Account, identity: UUID, next_step: NextStep | None) -> None:
    require_role(actor, Role.THERAPIST)
    scoped = _scoped(actor).filter(pk=identity)
    row = _session(scoped.first())
    active = {
        account.pk: account
        for account in Account.objects.select_for_update()
        .filter(pk__in=(actor.pk, row.learner_id), is_active=True)
        .order_by("pk")
    }
    if len(active) != 2:
        raise NotFoundError
    row = _session(scoped.select_for_update(of=("self",)).first())
    row.feedback_ct = (
        seal(active[row.learner_id], _location(row), next_step.value.encode())
        if next_step
        else None
    )
    row.feedback_published_at = timezone.now() if next_step else None
    row.save(update_fields=["feedback_ct", "feedback_published_at"])
