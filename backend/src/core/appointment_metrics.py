"""Platform-level operational metrics from the last complete reporting month."""

from dataclasses import dataclass
from datetime import date, time, timedelta

from django.db.models import Count, Q

from core.models import Account, Booking, BookingStatus, Role
from core.planner_dates import at_tehran_time, tehran_today
from core.verification import require_role

MIN_CLIENTS = 5


@dataclass(frozen=True)
class Report:
    first_day: date
    last_day: date
    appointments: int | None
    cancellation_percent: int | None
    attendance_record_percent: int | None


def month(admin: Account) -> Report:
    require_role(admin, Role.ADMIN)
    end = tehran_today().replace(day=1)
    last_day = end - timedelta(days=1)
    first_day = last_day.replace(day=1)
    cancelled = Q(status=BookingStatus.CANCELLED)
    kept = Q(status=BookingStatus.BOOKED)
    recorded = kept & Q(sessionattendance__isnull=False)
    unrecorded = kept & Q(sessionattendance__isnull=True)
    counts = Booking.objects.filter(
        cancelled | kept,
        client__is_active=True,
        slot__start_at__gte=at_tehran_time(first_day, time.min),
        slot__start_at__lt=at_tehran_time(end, time.min),
    ).aggregate(
        total=Count("pk"),
        clients=Count("client", distinct=True),
        cancelled=Count("pk", filter=cancelled),
        cancelled_clients=Count("client", filter=cancelled, distinct=True),
        kept=Count("pk", filter=kept),
        kept_clients=Count("client", filter=kept, distinct=True),
        recorded=Count("pk", filter=recorded),
        recorded_clients=Count("client", filter=recorded, distinct=True),
        unrecorded_clients=Count("client", filter=unrecorded, distinct=True),
    )
    return Report(
        first_day=first_day,
        last_day=last_day,
        appointments=counts["total"] if counts["clients"] >= MIN_CLIENTS else None,
        cancellation_percent=(
            round(100 * counts["cancelled"] / counts["total"])
            if min(counts["cancelled_clients"], counts["kept_clients"]) >= MIN_CLIENTS
            else None
        ),
        attendance_record_percent=(
            round(100 * counts["recorded"] / counts["kept"])
            if min(counts["recorded_clients"], counts["unrecorded_clients"]) >= MIN_CLIENTS
            else None
        ),
    )
