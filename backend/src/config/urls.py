from django.http import HttpRequest, HttpResponse
from django.urls import path
from ninja import NinjaAPI
from ninja.errors import ValidationError

from core.api import router as core_router
from core.api_appointment_metrics import router as appointment_metrics_router
from core.api_assessment_instruments import router as assessment_instruments_router
from core.api_booking import router as booking_router
from core.api_calls import router as calls_router
from core.api_centre_training import router as centre_training_router
from core.api_checkout import router as checkout_router
from core.api_exercises import router as exercises_router
from core.api_journal import router as journal_router
from core.api_learning_pack_checkout import router as learning_pack_checkout_router
from core.api_learning_pack_review import router as learning_pack_review_router
from core.api_learning_packs import router as learning_packs_router
from core.api_marketplace import router as marketplace_router
from core.api_marketplace_orders import router as marketplace_orders_router
from core.api_mentoring import router as mentoring_router
from core.api_planner import CalendarAuthenticationError
from core.api_planner import router as planner_router
from core.api_planner_reminders import router as planner_reminders_router
from core.api_record import router as record_router
from core.api_referrals import router as referrals_router
from core.api_resources import router as resources_router
from core.api_search import router as search_router
from core.api_service_shortlist import router as service_shortlist_router
from core.api_verification import router as verification_router
from core.api_workplace_programs import router as workplace_programs_router
from core.api_workshop_agenda import router as workshop_agenda_router
from core.api_workshop_breakouts import router as workshop_breakouts_router
from core.api_workshop_broadcast import router as workshop_broadcast_router
from core.api_workshop_checkout import router as workshop_checkout_router
from core.api_workshop_discussion import router as workshop_discussion_router
from core.api_workshop_usefulness import router as workshop_usefulness_router
from core.api_workshops import router as workshop_router
from core.auth import consented
from core.errors import ServiceError

# Default-deny: every route requires a session with current consent unless it opts out.
api = NinjaAPI(title="core", version="0.1.0", auth=consented)
api.add_router("", core_router)
api.add_router("", appointment_metrics_router)
api.add_router("", verification_router)
api.add_router("", search_router)
api.add_router("", booking_router)
api.add_router("", calls_router)
api.add_router("", centre_training_router)
api.add_router("", journal_router)
api.add_router("", exercises_router)
api.add_router("", checkout_router)
api.add_router("", resources_router)
api.add_router("", planner_router)
api.add_router("", planner_reminders_router)
api.add_router("", record_router)
api.add_router("", assessment_instruments_router)
api.add_router("", referrals_router)
api.add_router("", workshop_router)
api.add_router("", workshop_agenda_router)
api.add_router("", workshop_breakouts_router)
api.add_router("", workshop_broadcast_router)
api.add_router("", workshop_checkout_router)
api.add_router("", workshop_discussion_router)
api.add_router("", workshop_usefulness_router)
api.add_router("", marketplace_router)
api.add_router("", service_shortlist_router)
api.add_router("", marketplace_orders_router)
api.add_router("", learning_packs_router)
api.add_router("", learning_pack_checkout_router)
api.add_router("", learning_pack_review_router)
api.add_router("", mentoring_router)
api.add_router("", workplace_programs_router)


@api.exception_handler(ServiceError)
def service_error(request: HttpRequest, exc: ServiceError) -> HttpResponse:
    return api.create_response(request, {"detail": exc.code}, status=exc.status)


@api.exception_handler(CalendarAuthenticationError)
def calendar_authentication_required(
    request: HttpRequest, exc: CalendarAuthenticationError
) -> HttpResponse:
    response = HttpResponse(status=401)
    response["WWW-Authenticate"] = 'Basic realm="Planner Calendar"'
    response["Cache-Control"] = "no-store"
    return response


@api.exception_handler(ValidationError)
def invalid(request: HttpRequest, exc: ValidationError) -> HttpResponse:
    """Pydantic echoes the rejected input; a rejected phone number must not come back."""
    detail = [{"loc": e.get("loc"), "msg": e.get("msg")} for e in exc.errors]
    return api.create_response(request, {"detail": detail}, status=422)


urlpatterns = [path("api/", api.urls)]
