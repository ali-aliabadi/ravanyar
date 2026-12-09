from datetime import date

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema

from core import appointment_metrics, learning_pack_metrics
from core.auth import current

router = Router()


class AppointmentMetrics(Schema):
    first_day: date
    last_day: date
    appointments: int | None
    cancellation_percent: int | None
    attendance_record_percent: int | None


class LearningMetrics(Schema):
    attempts: int | None
    granted_percent: int | None
    completed_percent: int | None


class ProductMetrics(Schema):
    appointments: AppointmentMetrics
    learning: LearningMetrics


@router.get("/admin/appointment-metrics", response=AppointmentMetrics)
def report(request: HttpRequest, response: HttpResponse) -> appointment_metrics.Report:
    response["Cache-Control"] = "no-store"
    return appointment_metrics.month(current(request).account)


@router.get("/admin/product-metrics", response=ProductMetrics)
def product_report(request: HttpRequest, response: HttpResponse) -> ProductMetrics:
    response["Cache-Control"] = "no-store"
    admin = current(request).account
    appointments = appointment_metrics.month(admin)
    learning = learning_pack_metrics.for_month(admin, appointments.first_day, appointments.last_day)
    return ProductMetrics(
        appointments=AppointmentMetrics.model_validate(appointments),
        learning=LearningMetrics.model_validate(learning),
    )
