"""Publisher metadata and the client's explicit preferences for Explore."""

import json
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from django.db import transaction

from core.access import authorize, seal, unseal
from core.crypto import aad
from core.errors import NotFoundError, WrongStateError
from core.models import Account, Purpose, Role
from core.verification import require_role


class ResourceId(StrEnum):
    STRESS_GUIDE_FA = "stress-guide-fa"
    STRESS_QUESTIONS = "stress-questions"
    STRESS_VIDEO = "stress-video"
    SLEEP_GUIDE = "sleep-guide"
    SLEEP_AUDIO = "sleep-audio"
    MENTAL_HEALTH = "mental-health"
    TEEN_SUPPORT_FA = "teen-support-fa"
    LONELINESS_PODCAST = "loneliness-podcast"
    COMMUNITY_MENTAL_HEALTH = "community-mental-health"
    SELF_HELP_HANDBOOK = "self-help-handbook"


class Topic(StrEnum):
    STRESS = "stress"
    SLEEP = "sleep"
    WELLBEING = "wellbeing"


class Format(StrEnum):
    ARTICLE = "article"
    GUIDE = "guide"
    AUDIO = "audio"
    PODCAST = "podcast"
    VIDEO = "video"
    BOOK = "book"


class Audience(StrEnum):
    GENERAL = "general"
    CAREGIVERS = "caregivers"
    PROFESSIONAL = "professional"


class Difficulty(StrEnum):
    INTRODUCTORY = "introductory"
    IN_DEPTH = "in_depth"


@dataclass(frozen=True)
class Resource:
    id: ResourceId
    topic: Topic
    title: str
    publisher: str
    language: str
    description: str
    url: str
    format: Format
    audience: Audience = Audience.GENERAL
    difficulty: Difficulty = Difficulty.INTRODUCTORY
    source_date: date | None = None
    date_kind: Literal["published", "reviewed"] | None = None
    editorial_reviewed_at: datetime | None = None
    original_author: str | None = None
    author_credit_url: str | None = None


_WHO = "سازمان جهانی بهداشت"
_NHS = "خدمات ملی سلامت بریتانیا"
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
            url="https://www.who.int/publications/i/item/9789240003927",
            format=Format.GUIDE,
            original_author="Russ Harris",
            author_credit_url="https://iris.who.int/bitstream/handle/10665/331901/9789240003910-eng.pdf#page=8",
        ),
        Resource(
            id=ResourceId.STRESS_QUESTIONS,
            topic=Topic.STRESS,
            title="پرسش و پاسخ دربارهٔ استرس",
            publisher=_WHO,
            language="انگلیسی",
            description="پاسخ‌های سازمان جهانی بهداشت به پرسش‌های رایج دربارهٔ استرس در زندگی روزمره.",
            url="https://www.who.int/news-room/questions-and-answers/item/stress",
            format=Format.ARTICLE,
            source_date=date(2026, 3, 30),
            date_kind="published",
        ),
        Resource(
            id=ResourceId.SLEEP_GUIDE,
            topic=Topic.SLEEP,
            title="آشنایی با مشکلات خواب",
            publisher=_NHS,
            language="انگلیسی",
            description="راهنمای عمومی دربارهٔ خواب و عوامل رایج دشواری در خوابیدن.",
            url="https://www.nhs.uk/every-mind-matters/mental-health-issues/sleep/",
            format=Format.GUIDE,
        ),
        Resource(
            id=ResourceId.STRESS_VIDEO,
            topic=Topic.STRESS,
            title="ویدئوی معرفی راهنمای مدیریت استرس",
            publisher=_WHO,
            language="انگلیسی",
            description="معرفی کوتاه راهنمای مصور سازمان جهانی بهداشت دربارهٔ مدیریت استرس.",
            url="https://www.youtube.com/watch?v=E3Cts45FNrk",
            format=Format.VIDEO,
            source_date=date(2020, 11, 4),
            date_kind="published",
        ),
        Resource(
            id=ResourceId.MENTAL_HEALTH,
            topic=Topic.WELLBEING,
            title="آشنایی با سلامت روان",
            publisher=_WHO,
            language="انگلیسی",
            description="مروری بر سلامت روان، عوامل مؤثر بر آن و نقش خدمات اجتماعی و بهداشتی.",
            url="https://www.who.int/news-room/fact-sheets/detail/mental-health-strengthening-our-response",
            format=Format.ARTICLE,
            source_date=date(2026, 9, 11),
            date_kind="published",
        ),
        Resource(
            id=ResourceId.SLEEP_AUDIO,
            topic=Topic.SLEEP,
            title="راهنمای صوتی مشکلات خواب",
            publisher=_NHS,
            language="انگلیسی",
            description="فایل صوتی Sleep problems در مجموعهٔ راهنماهای صوتی NHS.",
            url="https://www.nhs.uk/mental-health/self-help/guides-tools-and-activities/mental-wellbeing-audio-guides/",
            format=Format.AUDIO,
            source_date=date(2024, 3, 2),
            date_kind="reviewed",
        ),
        Resource(
            id=ResourceId.LONELINESS_PODCAST,
            topic=Topic.WELLBEING,
            title="پادکست تنهایی و سلامت",
            publisher=_WHO,
            language="انگلیسی",
            description="گفت‌وگو دربارهٔ تنهایی و ارتباط اجتماعی در مجموعهٔ Off the Record.",
            url=(
                "https://www.who.int/podcasts/series/off-the-record/"
                "episode-2-the-body-keeps-the-score-loneliness-and-your-health"
            ),
            format=Format.PODCAST,
            source_date=date(2026, 8, 24),
            date_kind="published",
        ),
        Resource(
            id=ResourceId.TEEN_SUPPORT_FA,
            topic=Topic.WELLBEING,
            title="حمایت از سلامت روان نوجوانان",
            publisher="یونیسف ایران",
            language="فارسی",
            description="مطلب فارسی برای والدین و مراقبان دربارهٔ ارتباط و حمایت در دوران نوجوانی.",
            url=(
                "https://www.unicef.org/iran/داستان/سلامت-روان-نوجوانان-چگونه-از-آنها-حمایت-کنیم؟"
            ),
            format=Format.ARTICLE,
            audience=Audience.CAREGIVERS,
            source_date=date(2025, 8, 17),
            date_kind="published",
        ),
        Resource(
            id=ResourceId.COMMUNITY_MENTAL_HEALTH,
            topic=Topic.WELLBEING,
            title="راهنمای خدمات سلامت روان جامعه‌محور",
            publisher=_WHO,
            language="انگلیسی",
            description="راهنمای ارائه‌دهندگان و برنامه‌ریزان خدمات سلامت روان.",
            url="https://www.who.int/publications/i/item/9789240025707",
            format=Format.GUIDE,
            audience=Audience.PROFESSIONAL,
            difficulty=Difficulty.IN_DEPTH,
            source_date=date(2021, 6, 9),
            date_kind="published",
        ),
        Resource(
            id=ResourceId.SELF_HELP_HANDBOOK,
            topic=Topic.WELLBEING,
            title="کتابچهٔ اجرای برنامه‌های خودیاری روان‌شناختی",
            publisher=_WHO,
            language="انگلیسی",
            description="مرجع سازمان جهانی بهداشت برای مدیران و ارائه‌دهندگان خدمات سلامت.",
            url="https://www.who.int/publications/i/item/9789240120785",
            format=Format.BOOK,
            audience=Audience.PROFESSIONAL,
            difficulty=Difficulty.IN_DEPTH,
            source_date=date(2026, 6, 1),
            date_kind="published",
        ),
    )
}


def _location(client: Account) -> bytes:
    return aad("core_account", "explore_topics", client.pk)


def _dismissal_location(client: Account) -> bytes:
    return aad("core_account", "explore_dismissals", client.pk)


@dataclass(frozen=True)
class Preferences:
    topics: list[Topic]
    reviewed_only: bool = False


def preferences(client: Account) -> Preferences:
    require_role(client, Role.CLIENT)
    if client.explore_topics_ct is None:
        return Preferences([])
    grant = authorize(client, client, Purpose.EXPLORE)
    raw = unseal(grant, client, _location(client), bytes(client.explore_topics_ct))
    saved = json.loads(raw)
    if isinstance(saved, list):
        return Preferences([Topic(value) for value in saved])
    return Preferences([Topic(value) for value in saved["topics"]], saved["reviewed_only"])


def _lock_client(client: Account) -> Account:
    require_role(client, Role.CLIENT)
    owner = Account.objects.select_for_update().filter(pk=client.pk, is_active=True).first()
    if owner is None:
        raise NotFoundError
    return owner


@transaction.atomic
def set_preferences(client: Account, topics: list[Topic], reviewed_only: bool | None) -> None:
    owner = _lock_client(client)
    selected = sorted(set(topics))
    if selected:
        if reviewed_only is None:
            reviewed_only = preferences(owner).reviewed_only
        stored = {"topics": selected, "reviewed_only": True} if reviewed_only else selected
        owner.explore_topics_ct = seal(owner, _location(owner), json.dumps(stored).encode())
        owner.save(update_fields=["explore_topics_ct"])
    else:
        owner.explore_topics_ct = None
        owner.explore_dismissals_ct = None
        owner.save(update_fields=["explore_topics_ct", "explore_dismissals_ct"])


def dismissals(client: Account) -> list[ResourceId]:
    require_role(client, Role.CLIENT)
    if client.explore_dismissals_ct is None:
        return []
    grant = authorize(client, client, Purpose.EXPLORE)
    raw = unseal(grant, client, _dismissal_location(client), bytes(client.explore_dismissals_ct))
    saved = json.loads(raw)
    return [identity for identity in ResourceId if identity in saved]


@transaction.atomic
def set_dismissal(client: Account, identity: ResourceId, dismiss: bool) -> None:
    owner = _lock_client(client)
    if dismiss and CATALOG[identity].topic not in preferences(owner).topics:
        raise WrongStateError
    current = set(dismissals(owner))
    if dismiss:
        current.add(identity)
    else:
        current.discard(identity)
    owner.explore_dismissals_ct = (
        seal(owner, _dismissal_location(owner), json.dumps(sorted(current)).encode())
        if current
        else None
    )
    owner.save(update_fields=["explore_dismissals_ct"])
