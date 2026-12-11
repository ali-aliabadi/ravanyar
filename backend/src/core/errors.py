"""Service failures the API turns into a status and a fixed code. Never carries input."""


class ServiceError(Exception):
    status = 400
    code = "bad_request"


class AccessDeniedError(ServiceError):
    status = 403
    code = "forbidden"


class ConsentRequiredError(ServiceError):
    status = 403
    code = "consent_required"


class OutdatedVersionError(ServiceError):
    status = 422
    code = "outdated_version"


class CodeRejectedError(ServiceError):
    status = 400
    code = "code_rejected"


class RateLimitedError(ServiceError):
    status = 429
    code = "rate_limited"


class SmsUnavailableError(ServiceError):
    status = 503
    code = "sms_unavailable"


class PaymentRequiredError(ServiceError):
    status = 402
    code = "payment_required"


class PaymentUnavailableError(ServiceError):
    status = 503
    code = "payment_unavailable"


class PaymentAmountChangedError(ServiceError):
    status = 409
    code = "payment_amount_changed"


class RoomUnavailableError(ServiceError):
    status = 503
    code = "room_unavailable"


class TranscriptionUnavailableError(ServiceError):
    status = 503
    code = "transcription_unavailable"


class NotFoundError(ServiceError):
    status = 404
    code = "not_found"


class WrongStateError(ServiceError):
    """The object is not in a state that allows this, e.g. editing a profile under review."""

    status = 409
    code = "wrong_state"


class IncompleteError(ServiceError):
    status = 422
    code = "incomplete"


class BadFileError(ServiceError):
    status = 422
    code = "bad_file"


class BadAudioError(ServiceError):
    status = 422
    code = "bad_audio"


class BadDeadlineError(ServiceError):
    status = 422
    code = "bad_deadline"


class BadAssessmentDateError(ServiceError):
    status = 422
    code = "bad_assessment_date"


class BadTimeError(ServiceError):
    """A slot in the past, beyond the booking horizon, or overlapping another (SPEC-0004)."""

    status = 422
    code = "bad_time"


class BadWorkshopTimeError(ServiceError):
    status = 422
    code = "bad_workshop_time"


class WorkshopFullError(ServiceError):
    status = 409
    code = "workshop_full"
