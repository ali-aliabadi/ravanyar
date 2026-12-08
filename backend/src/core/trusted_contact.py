"""A client-owned phone number used only by the private contact screen."""

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role
from core.verification import require_role


def _location(owner: Account) -> bytes:
    return aad("core_account", "trusted_contact", owner.pk)


def read(owner: Account) -> str | None:
    require_role(owner, Role.CLIENT)
    if owner.trusted_contact_ct is None:
        return None
    grant = authorize(owner, owner, Purpose.TRUSTED_CONTACT)
    return unseal(grant, owner, _location(owner), bytes(owner.trusted_contact_ct)).decode()


@transaction.atomic
def write(owner: Account, number: str | None) -> None:
    require_role(owner, Role.CLIENT)
    locked = Account.objects.select_for_update().filter(pk=owner.pk, is_active=True).first()
    if locked is None:
        raise NotFoundError
    locked.trusted_contact_ct = seal(locked, _location(locked), number.encode()) if number else None
    locked.save(update_fields=["trusted_contact_ct"])
