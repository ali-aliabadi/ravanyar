"""A structured educational follow-up given by the mentor to their learner."""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core import mentoring_requests
from core.access import Grant, authorize, seal, unseal
from core.crypto import aad, blind_index
from core.errors import NotFoundError, OutdatedVersionError, WrongStateError
from core.models import Account, MentorRequest, Purpose, Review, Role
from core.verification import require_role


class NextStep(StrEnum):
    PRACTICE = "practice"
    REVIEW_MATERIAL = "review_material"
    OBJECTIVE_MET = "objective_met"


class Progress(StrEnum):
    STARTED = "started"
    DONE = "done"
    NEED_HELP = "need_help"


@dataclass(frozen=True)
class Recommendation:
    next_step: NextStep
    material: str | None = None


@dataclass(frozen=True)
class Feedback:
    next_step: NextStep | None = None
    published_at: datetime | None = None
    revision: str | None = None
    progress: Progress | None = None
    material: str | None = None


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


def _revision(row: MentorRequest) -> str | None:
    if row.feedback_ct is None:
        return None
    return blind_index(f"academic-progress:{row.pk}:{bytes(row.feedback_ct).hex()}")


def _progress_location(row: MentorRequest, revision: str) -> bytes:
    return aad("core_mentorrequest", f"learner_progress:{revision}", row.pk)


def _recommendation(row: MentorRequest, grant: Grant) -> Recommendation:
    assert row.feedback_ct is not None
    plain = unseal(grant, row.learner, _location(row), bytes(row.feedback_ct)).decode()
    if not plain.startswith("{"):
        return Recommendation(NextStep(plain))
    payload = json.loads(plain)
    return Recommendation(NextStep(payload["next_step"]), payload.get("material"))


def read(actor: Account, identity: UUID) -> Feedback:
    row = _session(_scoped(actor).filter(pk=identity).first())
    if row.feedback_ct is None:
        return Feedback()
    grant = authorize(actor, row.learner, Purpose.MENTOR_FEEDBACK, resource=row.pk)
    revision = _revision(row) if actor.role == Role.CLIENT else None
    progress = None
    if revision is not None and row.learner_progress_ct is not None:
        progress = Progress(
            unseal(
                grant,
                row.learner,
                _progress_location(row, revision),
                bytes(row.learner_progress_ct),
            ).decode()
        )
    recommendation = _recommendation(row, grant)
    return Feedback(
        recommendation.next_step,
        row.feedback_published_at,
        revision,
        progress,
        recommendation.material,
    )


@transaction.atomic
def write(
    actor: Account,
    identity: UUID,
    next_step: NextStep | None,
    *,
    material: str | None = None,
    update_material: bool = False,
) -> None:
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
    if row.feedback_ct is not None and next_step is not None:
        grant = authorize(actor, row.learner, Purpose.MENTOR_FEEDBACK, resource=row.pk)
        previous = _recommendation(row, grant)
        if not update_material:
            material = previous.material
        if previous == Recommendation(next_step, material):
            return
    row.feedback_ct = (
        seal(
            active[row.learner_id],
            _location(row),
            json.dumps(asdict(Recommendation(next_step, material))).encode(),
        )
        if next_step
        else None
    )
    row.feedback_published_at = timezone.now() if next_step else None
    row.learner_progress_ct = None
    row.save(update_fields=["feedback_ct", "feedback_published_at", "learner_progress_ct"])


@transaction.atomic
def set_progress(actor: Account, identity: UUID, revision: str, progress: Progress | None) -> None:
    require_role(actor, Role.CLIENT)
    row = _session(_scoped(actor).select_for_update(of=("self",)).filter(pk=identity).first())
    if _revision(row) != revision:
        raise OutdatedVersionError
    row.learner_progress_ct = (
        seal(row.learner, _progress_location(row, revision), progress.value.encode())
        if progress is not None
        else None
    )
    row.save(update_fields=["learner_progress_ct"])
