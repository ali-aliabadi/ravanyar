"""Owner-selected filters for the sponsored storefront."""

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.marketplace_orders import lock_owner
from core.models import Account, Purpose, Role
from core.models.catalog_product import SponsorTopic
from core.verification import require_role


def _location(client: Account) -> bytes:
    return aad("core_account", "marketplace_sponsor_topic", client.pk)


def read_topic(client: Account) -> SponsorTopic:
    require_role(client, Role.CLIENT)
    if client.marketplace_sponsor_topic_ct is None:
        return SponsorTopic.NONE
    grant = authorize(client, client, Purpose.MARKETPLACE_PREFERENCES)
    plaintext = unseal(grant, client, _location(client), bytes(client.marketplace_sponsor_topic_ct))
    return SponsorTopic(plaintext.decode())


@transaction.atomic
def save_topic(client: Account, topic: SponsorTopic) -> None:
    owner = lock_owner(client)
    owner.marketplace_sponsor_topic_ct = (
        seal(owner, _location(owner), topic.value.encode()) if topic else None
    )
    owner.save(update_fields=["marketplace_sponsor_topic_ct"])
