"""Publisher metadata and the client's explicit preferences for Explore."""

import json
from dataclasses import dataclass
from enum import StrEnum

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError
from core.models import Account, Purpose, Role
from core.verification import require_role


class ResourceId(StrEnum):
    STRESS_GUIDE_FA = "stress-guide-fa"
    STRESS_QUESTIONS = "stress-questions"
    SLEEP_GUIDE = "sleep-guide"
    MENTAL_HEALTH = "mental-health"


class Topic(StrEnum):
    STRESS = "stress"
    SLEEP = "sleep"
    WELLBEING = "wellbeing"


@dataclass(frozen=True)
class Resource:
    id: ResourceId
    topic: Topic
    title: str
    publisher: str
    language: str
    description: str
    url: str


_WHO = "سازمان جهانی بهداشت"
CATALOG: dict[str, Resource] = {
    item.id: item
    for item in (
        Resource(
            id=ResourceId.STRESS_GUIDE_FA,
            topic=Topic.STRESS,
            title="راهنمای مصور مدیریت استرس",
            publisher=_WHO,
            language="فارسی",
            description="نسخهٔ فارسی راهنمای مصور سازمان جهانی بهداشت دربارهٔ کنار آمدن با استرس.",
            url="https://who.canto.global/b/Q3UT3",
        ),
        Resource(
            id=ResourceId.STRESS_QUESTIONS,
            topic=Topic.STRESS,
            title="پرسش و پاسخ دربارهٔ استرس",
            publisher=_WHO,
            language="انگلیسی",
            description="پاسخ‌های سازمان جهانی بهداشت به پرسش‌های رایج دربارهٔ استرس در زندگی روزمره.",
            url="https://www.who.int/news-room/questions-and-answers/item/stress",
        ),
        Resource(
            id=ResourceId.SLEEP_GUIDE,
            topic=Topic.SLEEP,
            title="آشنایی با مشکلات خواب",
            publisher="خدمات ملی سلامت بریتانیا",
            language="انگلیسی",
            description="راهنمای عمومی دربارهٔ خواب و عوامل رایج دشواری در خوابیدن.",
            url="https://www.nhs.uk/every-mind-matters/mental-health-issues/sleep/",
        ),
        Resource(
            id=ResourceId.MENTAL_HEALTH,
            topic=Topic.WELLBEING,
            title="آشنایی با سلامت روان",
            publisher=_WHO,
            language="انگلیسی",
            description="مروری بر سلامت روان، عوامل مؤثر بر آن و نقش خدمات اجتماعی و بهداشتی.",
            url="https://www.who.int/news-room/fact-sheets/detail/mental-health-strengthening-our-response",
        ),
    )
}


def _location(client: Account) -> bytes:
    return aad("core_account", "explore_topics", client.pk)


def topics(client: Account) -> list[Topic]:
    require_role(client, Role.CLIENT)
    if client.explore_topics_ct is None:
        return []
    grant = authorize(client, client, Purpose.EXPLORE)
    raw = unseal(grant, client, _location(client), bytes(client.explore_topics_ct))
    return [Topic(value) for value in json.loads(raw)]


@transaction.atomic
def set_topics(client: Account, preferences: list[Topic]) -> None:
    require_role(client, Role.CLIENT)
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    selected = sorted(set(preferences))
    owner.explore_topics_ct = (
        seal(owner, _location(owner), json.dumps(selected).encode()) if selected else None
    )
    owner.save(update_fields=["explore_topics_ct"])
