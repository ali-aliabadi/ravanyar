from dataclasses import dataclass
from uuid import UUID

from django.conf import settings

from core import zarinpal
from core.crypto import blind_index
from core.models import Account, LearningPackPurchase, Role


@dataclass(frozen=True)
class Started:
    id: UUID
    amount: int
    payment_url: str


def demo_account(client: Account) -> bool:
    return (
        settings.PRELAUNCH
        and client.role == Role.CLIENT
        and any(client.phone_index == blind_index(phone) for phone in settings.TEST_PHONES)
    )


def demo_available(client: Account) -> bool:
    return demo_account(client) and zarinpal.learning_pack_mode() is None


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
