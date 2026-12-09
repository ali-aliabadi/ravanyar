"""Administrative review for confirmed payments that could not grant access."""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from core.access import authorize, live_pack_reconciliation_cases, unseal
from core.checkout import lock_active_client
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, LearningPackPurchase, PackPurchaseStatus, Purpose, Role
from core.verification import require_role


@dataclass(frozen=True)
class Reconciliation:
    id: UUID
    amount: int
    verified_at: datetime
    reference: str


def _unmatched() -> QuerySet[LearningPackPurchase]:
    return LearningPackPurchase.objects.filter(
        status=PackPurchaseStatus.REVIEW, verified_at__isnull=False
    )


def review_queue(admin: Account) -> QuerySet[LearningPackPurchase]:
    require_role(admin, Role.ADMIN)
    return (
        _unmatched()
        .filter(reviewed_at=None)
        .annotate(can_reconcile=Exists(live_pack_reconciliation_cases().filter(pk=OuterRef("pk"))))
        .only("id", "verified_at", "gateway_mode")
        .order_by("verified_at", "id")
    )


@transaction.atomic
def reconciliation_reference(admin: Account, identity: UUID) -> Reconciliation:
    require_role(admin, Role.ADMIN)
    eligible = live_pack_reconciliation_cases().filter(pk=identity)
    owner = eligible.values_list("client_id", flat=True).first()
    if owner is None:
        raise NotFoundError
    client = lock_active_client(owner)
    case = (
        eligible.select_for_update(of=("self",))
        .only("id", "verified_at", "offer_ct", "reference_ct")
        .first()
    )
    if case is None or case.reference_ct is None or case.verified_at is None:
        raise NotFoundError
    grant = authorize(admin, client, Purpose.LEARNING_PAYMENT_RECONCILIATION, resource=case.pk)
    quote = unseal(
        grant, client, aad("core_learningpackpurchase", "offer", case.pk), bytes(case.offer_ct)
    )
    reference = unseal(
        grant,
        client,
        aad("core_learningpackpurchase", "reference", case.pk),
        bytes(case.reference_ct),
    ).decode()
    return Reconciliation(case.pk, int(json.loads(quote)["amount"]), case.verified_at, reference)


@transaction.atomic
def acknowledge(admin: Account, identity: UUID) -> None:
    require_role(admin, Role.ADMIN)
    case = _unmatched().select_for_update().only("reviewed_at").filter(pk=identity).first()
    if case is None:
        raise NotFoundError
    if case.reviewed_at is None:
        case.reviewed_at = timezone.now()
        case.reviewed_by = admin
        case.save(update_fields=["reviewed_at", "reviewed_by"])
