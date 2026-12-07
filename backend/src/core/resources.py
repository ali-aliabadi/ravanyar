"""Publisher metadata for Explore and between-session exercises."""

from dataclasses import dataclass
from enum import StrEnum


class ResourceId(StrEnum):
    STRESS_GUIDE_FA = "stress-guide-fa"
    STRESS_QUESTIONS = "stress-questions"
    SLEEP_GUIDE = "sleep-guide"
    MENTAL_HEALTH = "mental-health"


@dataclass(frozen=True)
class Resource:
    id: ResourceId
    topic: str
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
            topic="stress",
            title="راهنمای مصور مدیریت استرس",
            publisher=_WHO,
            language="فارسی",
            description="نسخهٔ فارسی راهنمای مصور سازمان جهانی بهداشت دربارهٔ کنار آمدن با استرس.",
            url="https://who.canto.global/b/Q3UT3",
        ),
        Resource(
            id=ResourceId.STRESS_QUESTIONS,
            topic="stress",
            title="پرسش و پاسخ دربارهٔ استرس",
            publisher=_WHO,
            language="انگلیسی",
            description="پاسخ‌های سازمان جهانی بهداشت به پرسش‌های رایج دربارهٔ استرس در زندگی روزمره.",
            url="https://www.who.int/news-room/questions-and-answers/item/stress",
        ),
        Resource(
            id=ResourceId.SLEEP_GUIDE,
            topic="sleep",
            title="آشنایی با مشکلات خواب",
            publisher="خدمات ملی سلامت بریتانیا",
            language="انگلیسی",
            description="راهنمای عمومی دربارهٔ خواب و عوامل رایج دشواری در خوابیدن.",
            url="https://www.nhs.uk/every-mind-matters/mental-health-issues/sleep/",
        ),
        Resource(
            id=ResourceId.MENTAL_HEALTH,
            topic="wellbeing",
            title="آشنایی با سلامت روان",
            publisher=_WHO,
            language="انگلیسی",
            description="مروری بر سلامت روان، عوامل مؤثر بر آن و نقش خدمات اجتماعی و بهداشتی.",
            url="https://www.who.int/news-room/fact-sheets/detail/mental-health-strengthening-our-response",
        ),
    )
}
