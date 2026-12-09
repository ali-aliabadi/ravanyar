"""Preserve paid seat cancellations before the registration is changed."""

from datetime import datetime
from uuid import UUID

from django.db.models import Exists, OuterRef, Q

from core import zarinpal
from core.models import CheckoutStatus, Workshop, WorkshopCheckout


def record_locked(workshop: Workshop, now: datetime, client: UUID | None = None) -> None:
    active_seats = workshop.registrations.filter(
        cancelled_at=None,
        client_id=OuterRef("client_id"),
        participation_at=OuterRef("participation_at"),
        participation_version=OuterRef("participation_version"),
    )
    payments = WorkshopCheckout.objects.filter(
        Exists(active_seats),
        Q(demo=True) | Q(gateway_mode=zarinpal.Mode.LIVE, reference_ct__isnull=False),
        workshop=workshop,
        status=CheckoutStatus.BOOKED,
        verified_at__isnull=False,
        seat_cancelled_at__isnull=True,
    )
    if client is not None:
        payments = payments.filter(client_id=client)
    payments.update(seat_cancelled_at=now)
