from datetime import date, datetime, time
from typing import Annotated, Self
from uuid import UUID

from django.conf import settings
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import File, Form, Router, Schema, Status
from ninja.files import UploadedFile
from ninja.pagination import PageNumberPagination, paginate
from pydantic import Field, StringConstraints, model_validator

from core import journal, journal_sharing, journal_transcription, mood
from core.auth import current
from core.models import JournalAudioFormat, JournalEntry, JournalShare

router = Router()
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class EntryIn(Schema):
    body: Text
    category: journal.Category | None = None


class EntryDate(Schema):
    id: UUID
    created_at: datetime
    audio_format: JournalAudioFormat | None


class EntryOut(EntryDate):
    body: str
    category: journal.Category | None
    revision: UUID | None


class TextEdit(Schema):
    body: Text
    revision: UUID | None


class CategoryChoice(Schema):
    category: journal.Category | None


class BrowseIn(Schema):
    category: journal.Category | None = None
    days: journal.HistoryDays | None = None
    day: date | None = None

    @model_validator(mode="after")
    def one_period(self) -> Self:
        if self.days is not None and self.day is not None:
            raise ValueError("Choose one date or a date range")
        return self


class ActivityWindow(Schema):
    start_on: date
    end_on: date
    categories: dict[journal.Category, int]
    uncategorized: int


class AudioText(Schema):
    body: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]


class VoiceAvailability(Schema):
    enabled: bool
    preview: bool = False
    transcription_version: str | None = None


class TranscriptionConsentIn(Schema):
    version: Annotated[str, StringConstraints(max_length=32)]


class TranscriptionConsentOut(Schema):
    id: UUID


class ReminderIn(Schema):
    start_on: date
    at: Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
    frequency: journal.ReminderFrequency


class MoodIn(Schema):
    label: mood.Label


class MoodHistory(Schema):
    today: date
    ending: date
    items: list[mood.CheckIn]


class ShareIn(Schema):
    booking_id: UUID
    version: Annotated[str, StringConstraints(max_length=32)]
    duration_days: Annotated[int, Field(strict=True, ge=1, le=30)] | None = None
    revision: UUID | None = None


class ShareId(Schema):
    id: UUID


class ReceivedShare(ShareId):
    appointment_at: datetime
    entry_at: datetime
    expires_at: datetime | None
    audio: bool

    @staticmethod
    def resolve_appointment_at(row: JournalShare) -> datetime:
        return row.booking.slot.start_at

    @staticmethod
    def resolve_entry_at(row: JournalShare) -> datetime:
        return row.entry.created_at

    @staticmethod
    def resolve_audio(row: JournalShare) -> bool:
        return row.entry.audio_format is not None


class ReceivedText(Schema):
    body: str


@router.get("/me/journal", response=list[EntryDate])
@paginate(PageNumberPagination, page_size=20)
def dates(request: HttpRequest, response: HttpResponse) -> QuerySet[JournalEntry]:
    response["Cache-Control"] = "no-store"
    return journal.list_dates(current(request).account)


@router.post("/me/journal/browse", response=list[EntryDate])
@paginate(PageNumberPagination, page_size=20)
def browse(
    request: HttpRequest, response: HttpResponse, payload: BrowseIn
) -> QuerySet[JournalEntry]:
    response["Cache-Control"] = "no-store"
    return journal.list_dates(
        current(request).account, payload.category, days=payload.days, day=payload.day
    )


@router.get("/me/journal/activity", response=list[ActivityWindow])
def category_activity(request: HttpRequest, response: HttpResponse) -> list[journal.ActivityWindow]:
    response["Cache-Control"] = "no-store"
    return journal.category_activity(current(request).account)


@router.post("/me/journal", response={201: EntryDate})
def create(request: HttpRequest, response: HttpResponse, payload: EntryIn) -> Status[EntryDate]:
    response["Cache-Control"] = "no-store"
    entry = journal.create(current(request).account, payload.body, payload.category)
    return Status(201, EntryDate.model_validate(entry, from_attributes=True))


@router.post("/me/journal/audio", response={201: EntryDate})
def create_audio(
    request: HttpRequest,
    response: HttpResponse,
    audio: File[UploadedFile],
    category: Form[journal.Category | None] = None,
) -> Status[EntryDate]:
    response["Cache-Control"] = "no-store"
    entry = journal.create_audio(
        current(request).account, audio.read(journal.AUDIO_LIMIT + 1), category
    )
    return Status(201, EntryDate.model_validate(entry, from_attributes=True))


@router.get("/me/journal/audio", response=VoiceAvailability, exclude_defaults=True)
def voice_availability(request: HttpRequest, response: HttpResponse) -> VoiceAvailability:
    response["Cache-Control"] = "no-store"
    owner = current(request).account
    enabled = journal.voice_uploads(owner)
    return VoiceAvailability(
        enabled=enabled,
        preview=settings.PRELAUNCH and not enabled,
        transcription_version=(
            journal_transcription.VERSION if journal_transcription.available(owner) else None
        ),
    )


@router.get("/me/journal/mood", response=MoodHistory)
def mood_history(
    request: HttpRequest, response: HttpResponse, ending: date | None = None
) -> MoodHistory:
    response["Cache-Control"] = "no-store"
    today, end, items = mood.recent(current(request).account, ending)
    return MoodHistory(today=today, ending=end, items=items)


@router.put("/me/journal/mood", response={204: None})
def mood_save(request: HttpRequest, response: HttpResponse, payload: MoodIn) -> Status[None]:
    response["Cache-Control"] = "no-store"
    mood.save(current(request).account, payload.label)
    return Status(204, None)


@router.delete("/me/journal/mood/{day}", response={204: None})
def mood_delete(request: HttpRequest, response: HttpResponse, day: date) -> Status[None]:
    response["Cache-Control"] = "no-store"
    mood.delete(current(request).account, day)
    return Status(204, None)


@router.post("/me/journal/reminder")
def reminder(request: HttpRequest, payload: ReminderIn) -> HttpResponse:
    event = journal.reminder(
        current(request).account,
        payload.start_on,
        time.fromisoformat(payload.at),
        payload.frequency,
    )
    response = HttpResponse(event, content_type="text/calendar; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = 'attachment; filename="reminder.ics"'
    return response


@router.get("/me/journal/{entry_id}", response=EntryOut)
def detail(request: HttpRequest, response: HttpResponse, entry_id: UUID) -> EntryOut:
    response["Cache-Control"] = "no-store"
    entry, body, category = journal.read(current(request).account, entry_id)
    metadata = EntryDate.model_validate(entry, from_attributes=True)
    return EntryOut(
        id=metadata.id,
        created_at=metadata.created_at,
        body=body,
        audio_format=metadata.audio_format,
        category=category,
        revision=entry.text_revision,
    )


@router.put("/me/journal/{entry_id}/category", response={204: None})
def change_category(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, payload: CategoryChoice
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    journal.set_category(current(request).account, entry_id, payload.category)
    return Status(204, None)


@router.put("/me/journal/{entry_id}/text", response={204: None})
def edit_text(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, payload: TextEdit
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    journal.set_text(current(request).account, entry_id, payload.body, payload.revision)
    return Status(204, None)


@router.put("/me/journal/{entry_id}/audio-text", response={204: None})
def edit_audio_text(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, payload: AudioText
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    journal.set_audio_text(current(request).account, entry_id, payload.body)
    return Status(204, None)


@router.get("/me/journal/{entry_id}/audio")
def read_audio(request: HttpRequest, entry_id: UUID) -> HttpResponse:
    return _audio_response(*journal.read_audio(current(request).account, entry_id))


@router.post("/me/journal/{entry_id}/transcription", response={201: TranscriptionConsentOut})
def grant_transcription(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, payload: TranscriptionConsentIn
) -> Status[TranscriptionConsentOut]:
    response["Cache-Control"] = "no-store"
    receipt = journal_transcription.grant(current(request).account, entry_id, payload.version)
    return Status(201, TranscriptionConsentOut(id=receipt))


@router.post("/me/journal/{entry_id}/transcription/{receipt_id}", response=AudioText)
def request_transcription(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, receipt_id: UUID
) -> AudioText:
    response["Cache-Control"] = "no-store"
    body = journal_transcription.draft(current(request).account, entry_id, receipt_id)
    return AudioText(body=body)


@router.delete("/me/journal/{entry_id}/transcription/{receipt_id}", response={204: None})
def withdraw_transcription(request: HttpRequest, entry_id: UUID, receipt_id: UUID) -> Status[None]:
    journal_transcription.withdraw(current(request).account, entry_id, receipt_id)
    return Status(204, None)


def _audio_response(media: str, audio: bytes) -> HttpResponse:
    response = HttpResponse(audio, content_type=media)
    response["Cache-Control"] = "no-store"
    response["Content-Disposition"] = "attachment"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@router.delete("/me/journal/{entry_id}", response={204: None})
def delete(request: HttpRequest, response: HttpResponse, entry_id: UUID) -> Status[None]:
    response["Cache-Control"] = "no-store"
    journal.delete(current(request).account, entry_id)
    return Status(204, None)


@router.get("/me/journal/{entry_id}/share", response=journal_sharing.State)
def share_state(
    request: HttpRequest, response: HttpResponse, entry_id: UUID
) -> journal_sharing.State:
    response["Cache-Control"] = "no-store"
    return journal_sharing.state(current(request).account, entry_id)


@router.post("/me/journal/{entry_id}/share", response={201: ShareId})
def share(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, payload: ShareIn
) -> Status[ShareId]:
    response["Cache-Control"] = "no-store"
    receipt = journal_sharing.share(
        current(request).account,
        entry_id,
        payload.booking_id,
        payload.version,
        duration_days=payload.duration_days,
        revision=payload.revision,
    )
    return Status(201, ShareId(id=receipt))


@router.delete("/me/journal/{entry_id}/share/{share_id}", response={204: None})
def withdraw_share(
    request: HttpRequest, response: HttpResponse, entry_id: UUID, share_id: UUID
) -> Status[None]:
    response["Cache-Control"] = "no-store"
    journal_sharing.withdraw(current(request).account, entry_id, share_id)
    return Status(204, None)


@router.get("/therapist/journal-shares", response=list[ReceivedShare])
@paginate(PageNumberPagination, page_size=20)
def received(request: HttpRequest, response: HttpResponse) -> QuerySet[JournalShare]:
    response["Cache-Control"] = "no-store"
    return journal_sharing.received(current(request).account)


@router.get("/therapist/journal-shares/{share_id}", response=ReceivedText)
def received_text(request: HttpRequest, response: HttpResponse, share_id: UUID) -> ReceivedText:
    response["Cache-Control"] = "no-store"
    return ReceivedText(body=journal_sharing.read(current(request).account, share_id))


@router.get("/therapist/journal-shares/{share_id}/audio")
def received_audio(request: HttpRequest, share_id: UUID) -> HttpResponse:
    return _audio_response(*journal_sharing.read_recording(current(request).account, share_id))
