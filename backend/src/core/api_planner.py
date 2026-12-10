from base64 import b64decode
from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status
from ninja.security import HttpBasicAuth
from pydantic import Field, StrictBool, StringConstraints, model_validator

from core import planner, planner_calendar, planner_subscription, workshop_agenda
from core.api_calendar_files import ReminderIn, calendar_attachment
from core.auth import current
from core.planner import Cadence, Priority
from core.planner_dates import tehran_today

router = Router()
Page = Annotated[int, Field(ge=1)]


class TaskId(Schema):
    id: UUID


class TaskDetailsIn(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    priority: Priority = Priority.NORMAL


class TaskIn(TaskDetailsIn):
    due_on: date | None = None


class CreateTaskIn(TaskIn):
    weeks: Annotated[int, Field(strict=True, ge=1, le=8)] = 1
    days: Annotated[int, Field(strict=True, ge=1, le=61)] = 1

    @model_validator(mode="after")
    def one_cadence(self) -> "CreateTaskIn":
        if self.weeks > 1 and self.days > 1:
            raise ValueError("Choose daily or weekly recurrence")
        return self


class TaskOut(TaskIn, TaskId):
    complete: bool
    series_id: UUID | None
    cadence: Cadence | None


class TaskPage(Schema):
    items: list[TaskOut]
    count: int


class TodayReminder(Schema):
    due: bool


class CalendarConsent(Schema):
    version: Annotated[str, Field(max_length=32)]


class CalendarSubscriptionStatus(CalendarConsent):
    active: bool


class CalendarPassword(Schema):
    password: str


class CalendarAuthenticationError(Exception):
    pass


class CalendarAuthentication(HttpBasicAuth):
    def __call__(self, request: HttpRequest) -> str:
        value = request.headers.get(self.header, "")
        scheme, _, encoded = value.partition(" ")
        if scheme.lower() == self.openapi_scheme and len(encoded) <= 128:
            try:
                username, password = b64decode(encoded, validate=True).decode("ascii").split(":", 1)
            except ValueError:
                raise CalendarAuthenticationError from None
            if calendar := self.authenticate(request, username, password):
                return calendar
        raise CalendarAuthenticationError

    def authenticate(self, request: HttpRequest, username: str, password: str) -> str | None:
        return planner_subscription.feed(username, password)


class CompletionIn(Schema):
    complete: StrictBool


class SeriesProgress(Schema):
    completed: int
    total: int


class AppointmentOut(Schema):
    start_at: datetime


class WorkshopStageOut(AppointmentOut):
    kind: workshop_agenda.Kind


class DeadlineOut(TaskId):
    due_on: date
    complete: bool
    label: str


class AgendaOut(Schema):
    appointments: list[AppointmentOut]
    exercises: list[DeadlineOut]
    academic_sessions: list[AppointmentOut] = Field(default_factory=list)
    workshops: list[AppointmentOut] = Field(default_factory=list)
    goal_reviews: list[date] = Field(default_factory=list)
    workshop_stages: list[WorkshopStageOut] = Field(default_factory=list)


@router.get("/me/planner/calendar-subscription", response=CalendarSubscriptionStatus)
def calendar_subscription(
    request: HttpRequest, response: HttpResponse
) -> CalendarSubscriptionStatus:
    response["Cache-Control"] = "no-store"
    return CalendarSubscriptionStatus(
        version=planner_subscription.VERSION,
        active=planner_subscription.active(current(request).account),
    )


@router.post("/me/planner/calendar-subscription", response=CalendarPassword)
def enable_calendar(
    request: HttpRequest, response: HttpResponse, payload: CalendarConsent
) -> CalendarPassword:
    response["Cache-Control"] = "no-store"
    return CalendarPassword(
        password=planner_subscription.rotate(current(request).account, payload.version)
    )


@router.delete("/me/planner/calendar-subscription", response={204: None})
def disable_calendar(request: HttpRequest) -> Status[None]:
    planner_subscription.revoke(current(request).account)
    return Status(204, None)


@router.get("/planner/calendar.ics", auth=CalendarAuthentication())
def calendar_feed(request: HttpRequest) -> HttpResponse:
    contents: str = request.auth  # type: ignore[attr-defined]  # set by CalendarAuthentication
    response = HttpResponse(contents, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    return response


@router.get("/me/planner/agenda", response=AgendaOut, exclude_defaults=True)
def agenda(request: HttpRequest, response: HttpResponse, week: date) -> AgendaOut:
    response["Cache-Control"] = "no-store"
    return AgendaOut.model_validate(planner.agenda(current(request).account, week))


@router.get("/me/planner/agenda/{week}/learning-calendar")
def export_learning_week(
    request: HttpRequest, week: date, minutes_before: Annotated[int, Field(ge=0, le=120)] = 30
) -> HttpResponse:
    calendar = planner_calendar.learning_week(current(request).account, week, minutes_before)
    return calendar_attachment(calendar, "learning-week.ics")


@router.get("/me/planner/tasks", response=TaskPage)
def tasks(
    request: HttpRequest,
    response: HttpResponse,
    page: Page = 1,
    week: date | None = None,
    day: date | None = None,
) -> TaskPage:
    response["Cache-Control"] = "no-store"
    items, count = planner.page(current(request).account, page, week, day=day)
    return TaskPage(items=[TaskOut.model_validate(item) for item in items], count=count)


@router.get("/me/planner/tasks/overdue", response=TaskPage)
def overdue(request: HttpRequest, response: HttpResponse, page: Page = 1) -> TaskPage:
    response["Cache-Control"] = "no-store"
    items, count = planner.overdue_page(current(request).account, page)
    return TaskPage(items=[TaskOut.model_validate(item) for item in items], count=count)


@router.get("/me/planner/exercises/overdue", response=list[DeadlineOut])
def overdue_exercises(request: HttpRequest, response: HttpResponse) -> list[DeadlineOut]:
    response["Cache-Control"] = "no-store"
    items = planner.overdue_exercises(current(request).account)
    return [DeadlineOut.model_validate(item) for item in items]


@router.get("/me/planner/today-reminder", response=TodayReminder)
def today_reminder(
    request: HttpRequest, response: HttpResponse, include_exercises: bool = False
) -> TodayReminder:
    response["Cache-Control"] = "no-store"
    due = planner.has_tasks_due_on(
        current(request).account, tehran_today(), include_exercises=include_exercises
    )
    return TodayReminder(due=due)


@router.get("/me/planner/exercises/today", response=list[DeadlineOut])
def today_exercises(request: HttpRequest, response: HttpResponse) -> list[DeadlineOut]:
    response["Cache-Control"] = "no-store"
    items = planner.today_exercises(current(request).account)
    return [DeadlineOut.model_validate(item) for item in items]


@router.post("/me/planner/tasks/{task_id}/calendar")
def calendar(request: HttpRequest, task_id: UUID, payload: ReminderIn) -> HttpResponse:
    event = planner_calendar.task_calendar(
        current(request).account, task_id, time.fromisoformat(payload.at), payload.minutes_before
    )
    return calendar_attachment(event, "reminder.ics")


@router.post("/me/planner/tasks", response={201: TaskId})
def create(request: HttpRequest, response: HttpResponse, payload: CreateTaskIn) -> Status[TaskId]:
    response["Cache-Control"] = "no-store"
    identity = planner.create(
        current(request).account,
        payload.title,
        payload.priority,
        payload.due_on,
        payload.weeks,
        payload.days,
    )
    return Status(201, TaskId(id=identity))


@router.put("/me/planner/tasks/{task_id}", response={204: None})
def edit(
    request: HttpRequest, response: HttpResponse, task_id: UUID, payload: TaskIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    planner.edit(current(request).account, task_id, payload.title, payload.priority, payload.due_on)
    return Status(204, None)


@router.put("/me/planner/tasks/{task_id}/completion", response={204: None})
def complete(
    request: HttpRequest, response: HttpResponse, task_id: UUID, payload: CompletionIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    planner.complete(current(request).account, task_id, payload.complete)
    return Status(204, None)


@router.delete("/me/planner/tasks/{task_id}", response={204: None})
def delete(request: HttpRequest, response: HttpResponse, task_id: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    planner.delete(current(request).account, task_id)
    return Status(204, None)


@router.get("/me/planner/series/{series_id}/progress", response=SeriesProgress)
def series_progress(
    request: HttpRequest, response: HttpResponse, series_id: UUID
) -> SeriesProgress:
    response["Cache-Control"] = "no-store"
    completed, total = planner.series_progress(current(request).account, series_id)
    return SeriesProgress(completed=completed, total=total)


@router.post("/me/planner/series/{series_id}/calendar")
def export_series_calendar(
    request: HttpRequest, series_id: UUID, payload: ReminderIn
) -> HttpResponse:
    calendar = planner_calendar.series_calendar(
        current(request).account, series_id, time.fromisoformat(payload.at), payload.minutes_before
    )
    return calendar_attachment(calendar, "plan-reminders.ics")


@router.delete("/me/planner/series/{series_id}", response={204: None})
def stop_series(request: HttpRequest, response: HttpResponse, series_id: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    planner.stop_series(current(request).account, series_id)
    return Status(204, None)


@router.put("/me/planner/series/{series_id}", response={204: None})
def edit_series(
    request: HttpRequest, response: HttpResponse, series_id: UUID, payload: TaskDetailsIn
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    planner.edit_series(current(request).account, series_id, payload.title, payload.priority)
    return Status(204, None)
