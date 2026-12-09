from dataclasses import dataclass
from uuid import UUID

from core import zarinpal
from core.models import LearningPackPurchase


@dataclass(frozen=True)
class Started:
    id: UUID
    amount: int
    payment_url: str


def can_verify(row: LearningPackPurchase) -> bool:
    return zarinpal.can_verify(zarinpal.Mode(row.gateway_mode), row.gateway_account_index)


def request_authority(row: LearningPackPurchase, amount: int) -> str:
    mode = zarinpal.Mode(row.gateway_mode)
    callback = zarinpal.return_url(mode, "learning_checkout", row.pk)
    return zarinpal.request_payment(amount, callback, mode=mode)


def payment(row: LearningPackPurchase, amount: int, authority: str) -> Started:
    return Started(
        row.pk, amount, zarinpal.payment_url(authority, mode=zarinpal.Mode(row.gateway_mode))
    )
