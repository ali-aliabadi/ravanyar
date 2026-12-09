"""Settings shared by every environment. Environment-specific files import * from here."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]


def env(name: str, default: str | None = None) -> str:
    """Read a required environment variable. Fails loudly rather than defaulting in prod."""
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    },
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True
STATIC_URL = "static/"

# SPEC-0001. Accounts hold no plaintext identifier, so Django's User cannot be used (ADR 0004).
AUTH_USER_MODEL = "core.Account"

# The consent texts each version names. Publishing a new version means every account
# accepts it again before using the API. Draft versions refuse to start in production.
CONSENT_VERSIONS = {"terms": "terms-draft-0", "privacy": "privacy-draft-0"}
# SPEC-0005: consents a person may give or not; no route requires them.
OPTIONAL_CONSENTS = {
    "session_ai": "session-ai-draft-2",
    "appointment_sms": "appointment-sms-draft-1",
}

# SPEC-0005: the LiveKit server, as the app reaches it. Browsers use /livekit on this origin.
LIVEKIT_HOST = os.environ.get("LIVEKIT_HOST", "http://127.0.0.1:7880")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "ravanyar")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")
# SPEC-0005: Gemini drafts session summaries. Empty key: the assistant joins no call.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")

KAVENEGAR_API_KEY = os.environ.get("KAVENEGAR_API_KEY", "")
KAVENEGAR_TEMPLATE = os.environ.get("KAVENEGAR_TEMPLATE", "ravanyar-code")
KAVENEGAR_REMINDER_TEMPLATE = os.environ.get("KAVENEGAR_REMINDER_TEMPLATE", "ravanyar-reminder")

# Staging only (SPEC-0002): these numbers sign in with TEST_CODE and never reach Kavenegar.
# Empty everywhere except prod.py, which allows them only on a pre-launch deployment.
TEST_PHONES: frozenset[str] = frozenset()
TEST_CODE = ""
MOCK_STAGING = False
MOCK_STAGING_GATE_KEY = ""
ZARINPAL_SANDBOX_MERCHANT_ID = ""
ZARINPAL_LIVE_MERCHANT_ID = ""
ZARINPAL_LIVE_RETURN_URL = ""
ZARINPAL_LIVE_BOOKING_CHECKOUT = False
ZARINPAL_LIVE_LEARNING_CHECKOUT = False
ZARINPAL_LIVE_WORKSHOP_CHECKOUT = False
ZARINPAL_LIVE_MARKETPLACE_CHECKOUT = False
ZARINPAL_RETURN_URL = ""

# Uploads stay in memory and are encrypted before they are stored: never a plaintext temp
# file on disk. A file over the limit finds no handler and is refused (SPEC-0003).
FILE_UPLOAD_HANDLERS = ["django.core.files.uploadhandler.MemoryFileUploadHandler"]
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024 + 64 * 1024
# Production enables new recordings after the streaming proxy rule is installed.
VOICE_JOURNAL_UPLOADS = True

# Set only by prod.py, from RAVANYAR_PRELAUNCH. Staging seed data needs it (SPEC-0003).
PRELAUNCH = False
