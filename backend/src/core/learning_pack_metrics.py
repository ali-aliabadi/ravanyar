"""Aggregate sandbox checkout and self-reported lesson completion."""

from dataclasses import dataclass
from datetime import date, time, timedelta

from django.db.models import Count, Q

from core import zarinpal
from core.appointment_metrics import MIN_CLIENTS
from core.models import Account, LearningPackPurchase, PackPurchaseStatus, Role
from core.planner_dates import at_tehran_time
from core.verification import require_role


@dataclass(frozen=True)
class Report:
    attempts: int | None
    granted_percent: int | None
    completed_percent: int | None


def for_month(admin: Account, first_day: date, last_day: date) -> Report:
    require_role(admin, Role.ADMIN)
    start = at_tehran_time(first_day, time.min)
    end = at_tehran_time(last_day + timedelta(days=1), time.min)
    granted = Q(status=PackPurchaseStatus.GRANTED, verified_at__lt=end)
    completed = Q(completed_at__lt=end)
    counts = LearningPackPurchase.objects.filter(
        client__is_active=True,
        gateway_mode=zarinpal.Mode.SANDBOX,
        demo=False,
        created_at__gte=start,
        created_at__lt=end,
    ).aggregate(
        attempts=Count("pk"),
        clients=Count("client", distinct=True),
        granted=Count("pk", filter=granted),
        granted_clients=Count("client", filter=granted, distinct=True),
        other_clients=Count("client", filter=~granted, distinct=True),
        completed=Count("pk", filter=granted & completed),
        completed_clients=Count("client", filter=granted & completed, distinct=True),
        remaining_clients=Count("client", filter=granted & ~completed, distinct=True),
    )
    return Report(
        attempts=counts["attempts"] if counts["clients"] >= MIN_CLIENTS else None,
        granted_percent=(
            round(100 * counts["granted"] / counts["attempts"])
            if min(counts["granted_clients"], counts["other_clients"]) >= MIN_CLIENTS
            else None
        ),
        completed_percent=(
            round(100 * counts["completed"] / counts["granted"])
            if min(counts["completed_clients"], counts["remaining_clients"]) >= MIN_CLIENTS
            else None
        ),
    )
