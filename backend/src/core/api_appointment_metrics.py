from datetime import date

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema

from core import appointment_metrics
from core.auth import current

router = Router()


class AppointmentMetrics(Schema):
    first_day: date
    last_day: date
    appointments: int | None
    cancellation_percent: int | None
    attendance_record_percent: int | None


@router.get("/admin/appointment-metrics", response=AppointmentMetrics)
def report(request: HttpRequest, response: HttpResponse) -> appointment_metrics.Report:
    response["Cache-Control"] = "no-store"
    return appointment_metrics.month(current(request).account)
