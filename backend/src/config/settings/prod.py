"""Production. Every secret comes from the environment and fails loudly when absent."""

from urllib.parse import urlsplit
from uuid import UUID

from django.core.exceptions import ImproperlyConfigured

from core.crypto import load_key, normalise_phone
from core.zarinpal import BROWSER_RETURN_PATH

from .base import *
from .base import BASE_DIR, CONSENT_VERSIONS, OPTIONAL_CONSENTS, env

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS").split(",")

# ADR 0004: both keys live outside the database; a missing or malformed key stops startup.
MASTER_KEY = load_key("RAVANYAR_MASTER_KEY", env("RAVANYAR_MASTER_KEY"))
BLIND_INDEX_KEY = load_key("RAVANYAR_BLIND_INDEX_KEY", env("RAVANYAR_BLIND_INDEX_KEY"))
KAVENEGAR_API_KEY = env("KAVENEGAR_API_KEY")
LIVEKIT_API_SECRET = env("LIVEKIT_API_SECRET")  # SPEC-0005: signs call tokens

# Pre-launch deployments (AGENTS.md §1) hold no real users, so draft consent texts are allowed.
PRELAUNCH = env("RAVANYAR_PRELAUNCH", "") == "1"
MOCK_STAGING = env("RAVANYAR_MOCK_STAGING", "") == "1"
if MOCK_STAGING and not PRELAUNCH:
    raise ImproperlyConfigured("RAVANYAR_MOCK_STAGING needs RAVANYAR_PRELAUNCH=1")
MOCK_STAGING_GATE_KEY = env("RAVANYAR_MOCK_STAGING_GATE_KEY", "")
if MOCK_STAGING and (len(MOCK_STAGING_GATE_KEY) < 32 or not MOCK_STAGING_GATE_KEY.isascii()):
    raise ImproperlyConfigured("RAVANYAR_MOCK_STAGING_GATE_KEY needs at least 32 ASCII characters")
ZARINPAL_SANDBOX_MERCHANT_ID = env("ZARINPAL_SANDBOX_MERCHANT_ID", "")
ZARINPAL_RETURN_URL = env("ZARINPAL_RETURN_URL", "")
ZARINPAL_LIVE_MERCHANT_ID = env("ZARINPAL_LIVE_MERCHANT_ID", "")
ZARINPAL_LIVE_RETURN_URL = env("ZARINPAL_LIVE_RETURN_URL", "")
ZARINPAL_LIVE_BOOKING_CHECKOUT = env("ZARINPAL_LIVE_BOOKING_CHECKOUT", "0") == "1"
ZARINPAL_LIVE_LEARNING_CHECKOUT = env("ZARINPAL_LIVE_LEARNING_CHECKOUT", "0") == "1"
ZARINPAL_LIVE_WORKSHOP_CHECKOUT = env("ZARINPAL_LIVE_WORKSHOP_CHECKOUT", "0") == "1"
ZARINPAL_LIVE_MARKETPLACE_CHECKOUT = env("ZARINPAL_LIVE_MARKETPLACE_CHECKOUT", "0") == "1"
VOICE_JOURNAL_UPLOADS = env("RAVANYAR_VOICE_JOURNAL_UPLOADS", "") == "1"
if ZARINPAL_SANDBOX_MERCHANT_ID:
    if not PRELAUNCH or MOCK_STAGING:
        raise ImproperlyConfigured("ZarinPal sandbox requires pre-launch without mock staging")
    try:
        valid_merchant = str(UUID(ZARINPAL_SANDBOX_MERCHANT_ID)) == ZARINPAL_SANDBOX_MERCHANT_ID
        callback = urlsplit(ZARINPAL_RETURN_URL)
    except ValueError as exc:
        raise ImproperlyConfigured("Invalid ZarinPal sandbox configuration") from exc
    if not valid_merchant:
        raise ImproperlyConfigured("Invalid ZarinPal sandbox merchant ID")
    if (
        callback.scheme != "https"
        or callback.hostname not in ALLOWED_HOSTS
        or callback.netloc != callback.hostname
        or callback.path not in ("", "/")
        or callback.query
        or callback.fragment
    ):
        raise ImproperlyConfigured("ZarinPal return URL must be the HTTPS site root")

live_checkout = any(
    (
        ZARINPAL_LIVE_BOOKING_CHECKOUT,
        ZARINPAL_LIVE_LEARNING_CHECKOUT,
        ZARINPAL_LIVE_WORKSHOP_CHECKOUT,
        ZARINPAL_LIVE_MARKETPLACE_CHECKOUT,
    )
)
if ZARINPAL_LIVE_MERCHANT_ID or live_checkout:
    if PRELAUNCH or MOCK_STAGING:
        raise ImproperlyConfigured("Live ZarinPal is unavailable on pre-launch deployments")
    try:
        valid_merchant = str(UUID(ZARINPAL_LIVE_MERCHANT_ID)) == ZARINPAL_LIVE_MERCHANT_ID
    except ValueError as exc:
        raise ImproperlyConfigured("Invalid ZarinPal live merchant ID") from exc
    if not valid_merchant:
        raise ImproperlyConfigured("Invalid ZarinPal live merchant ID")
    if live_checkout or ZARINPAL_LIVE_RETURN_URL:
        try:
            live_callback = urlsplit(ZARINPAL_LIVE_RETURN_URL)
            valid_callback = (
                live_callback.scheme == "https"
                and live_callback.hostname in ALLOWED_HOSTS
                and live_callback.netloc == live_callback.hostname
                and live_callback.path == BROWSER_RETURN_PATH
                and not live_callback.query
                and not live_callback.fragment
            )
        except ValueError as exc:
            raise ImproperlyConfigured("Invalid ZarinPal live return URL") from exc
        if not valid_callback:
            raise ImproperlyConfigured("ZarinPal live return URL must use the HTTPS return path")

VERSIONS = [*CONSENT_VERSIONS.values(), *OPTIONAL_CONSENTS.values()]
if not PRELAUNCH and any("-draft-" in version for version in VERSIONS):
    raise ImproperlyConfigured("placeholder consent versions cannot run in production (SPEC-0001)")

# SPEC-0002: staging test sign-in. Fails closed: refused unless RAVANYAR_PRELAUNCH=1, so the
# launch server, which must not set it, cannot run with a fixed sign-in code.
TEST_PHONES = frozenset(
    normalise_phone(raw) for raw in env("RAVANYAR_TEST_PHONES", "").split(",") if raw.strip()
)
TEST_CODE = env("RAVANYAR_TEST_CODE", "")
if TEST_PHONES and not PRELAUNCH:
    raise ImproperlyConfigured("RAVANYAR_TEST_PHONES needs RAVANYAR_PRELAUNCH=1 (SPEC-0002)")
if TEST_PHONES and not (len(TEST_CODE) == 6 and TEST_CODE.isascii() and TEST_CODE.isdigit()):
    raise ImproperlyConfigured("RAVANYAR_TEST_CODE must be 6 digits (SPEC-0002)")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }
}

STATIC_ROOT = BASE_DIR / "static"
STATIC_URL = "/api/static/"

# nginx terminates TLS and talks plain HTTP to the app on localhost.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
