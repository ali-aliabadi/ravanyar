from dataclasses import dataclass
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings

from core import zarinpal
from core.models import LearningPackPurchase


@dataclass(frozen=True)
class Started:
    id: UUID
    amount: int
    payment_url: str


def can_verify(row: LearningPackPurchase) -> bool:
    if row.gateway_mode == zarinpal.Mode.SANDBOX:
        return zarinpal.enabled()
    return zarinpal.live_enabled() and row.gateway_account_index == zarinpal.account_fingerprint(
        zarinpal.Mode.LIVE
    )


def request_authority(row: LearningPackPurchase, amount: int) -> str:
    mode = zarinpal.Mode(row.gateway_mode)
    return_url = (
        settings.ZARINPAL_LIVE_RETURN_URL
        if mode == zarinpal.Mode.LIVE
        else settings.ZARINPAL_RETURN_URL
    )
    callback = f"{return_url}?{urlencode({'learning_checkout': row.pk})}"
    return zarinpal.request_payment(amount, callback, mode=mode)


def payment(row: LearningPackPurchase, amount: int, authority: str) -> Started:
    return Started(
        row.pk, amount, zarinpal.payment_url(authority, mode=zarinpal.Mode(row.gateway_mode))
    )
