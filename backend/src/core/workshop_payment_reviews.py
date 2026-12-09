"""Staff access to verified workshop payments awaiting reconciliation."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from core.access import authorize, live_workshop_reconciliation_cases, unseal
from core.checkout import lock_active_client
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, CheckoutStatus, Purpose, Role, WorkshopCheckout
from core.verification import require_role


@dataclass(frozen=True)
class Reconciliation:
    id: UUID
    amount: int
    verified_at: datetime
    reference: str


def _unmatched() -> QuerySet[WorkshopCheckout]:
    return WorkshopCheckout.objects.filter(status=CheckoutStatus.REVIEW, verified_at__isnull=False)


def review_queue(admin: Account) -> QuerySet[WorkshopCheckout]:
    require_role(admin, Role.ADMIN)
    return (
        _unmatched()
        .filter(reviewed_at=None)
        .annotate(
            can_reconcile=Exists(live_workshop_reconciliation_cases().filter(pk=OuterRef("pk")))
        )
        .only("id", "verified_at", "gateway_mode")
        .order_by("verified_at", "id")
    )


@transaction.atomic
def reconciliation_reference(admin: Account, identity: UUID) -> Reconciliation:
    require_role(admin, Role.ADMIN)
    eligible = live_workshop_reconciliation_cases().filter(pk=identity)
    owner = eligible.values_list("client_id", flat=True).first()
    if owner is None:
        raise NotFoundError
    client = lock_active_client(owner)
    case = (
        eligible.select_for_update(of=("self",))
        .only("id", "verified_at", "amount_ct", "reference_ct")
        .first()
    )
    if case is None or case.reference_ct is None or case.verified_at is None:
        raise NotFoundError
    grant = authorize(admin, client, Purpose.WORKSHOP_PAYMENT_RECONCILIATION, resource=case.pk)
    amount = unseal(
        grant, client, aad("core_workshopcheckout", "amount", case.pk), bytes(case.amount_ct)
    )
    reference = unseal(
        grant, client, aad("core_workshopcheckout", "reference", case.pk), bytes(case.reference_ct)
    ).decode()
    return Reconciliation(case.pk, int(amount), case.verified_at, reference)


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
