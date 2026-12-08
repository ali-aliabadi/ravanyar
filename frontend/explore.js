import { field, h } from "./lib.js";

const TOPICS = { all: "همهٔ موضوع‌ها", stress: "استرس", sleep: "خواب", wellbeing: "سلامت روان" };
const WHO = "سازمان جهانی بهداشت";

const RESOURCES = [
  {
    topic: "stress", title: "راهنمای مصور مدیریت استرس", publisher: WHO, language: "فارسی",
    description: "نسخهٔ فارسی راهنمای مصور سازمان جهانی بهداشت دربارهٔ کنار آمدن با استرس.",
    url: "https://who.canto.global/b/Q3UT3",
  },
  {
    topic: "stress", title: "پرسش‌ها و پاسخ‌هایی دربارهٔ استرس", publisher: WHO, language: "انگلیسی",
    description: "پاسخ‌های سازمان جهانی بهداشت به پرسش‌های رایج دربارهٔ استرس و اثر آن بر زندگی روزمره.",
    url: "https://www.who.int/news-room/questions-and-answers/item/stress",
  },
  {
    topic: "sleep", title: "آشنایی با مشکلات خواب", publisher: "خدمات ملی سلامت بریتانیا", language: "انگلیسی",
    description: "راهنمای عمومی دربارهٔ خواب و عوامل رایجی که می‌توانند خوابیدن را دشوار کنند.",
    url: "https://www.nhs.uk/every-mind-matters/mental-health-issues/sleep/",
  },
  {
    topic: "wellbeing", title: "آشنایی با سلامت روان", publisher: WHO, language: "انگلیسی",
    description: "مروری عمومی بر سلامت روان، عوامل اثرگذار بر آن و نقش خدمات اجتماعی و بهداشتی.",
    url: "https://www.who.int/news-room/fact-sheets/detail/mental-health-strengthening-our-response",
  },
];

function renderExplore(view) {
  const topic = h("select", {}, Object.entries(TOPICS).map(([value, label]) => h("option", { value }, label)));
  const resources = h("section", { class: "directory-grid", "aria-label": "منابع آموزشی", "aria-live": "polite" });
  function filter() {
    const matching = RESOURCES.filter((resource) => topic.value === "all" || resource.topic === topic.value);
    resources.replaceChildren(...matching.map((resource) => h("article", { class: "card stack" },
      h("div", {}, h("h2", {}, resource.title),
        h("small", { class: "muted" }, `${resource.publisher}، ${resource.language}`)),
      h("p", { class: "muted" }, resource.description),
      h("div", {}, h("a", { class: "btn ghost small", href: resource.url, target: "_blank",
        rel: "noopener noreferrer", "aria-label": `باز کردن منبع ${resource.title}` }, "باز کردن منبع")))));
  }
  topic.addEventListener("change", filter);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "منابع آموزشی")),
    h("div", { class: "card" }, field("موضوع", topic)), resources);
  filter();
}

export const exploreTab = { id: "explore", label: "اکسپلور", render: renderExplore };
