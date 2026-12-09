import { showStudyProgress, studyProgressButton } from "./academic-study-progress.js";
import { fa, h } from "./lib.js";

const READINGS = [
  {
    id: "reproducibility",
    title: "تکرارپذیری یافته‌های روان‌شناسی",
    original: "Estimating the reproducibility of psychological science",
    authors: "Open Science Collaboration",
    journal: "Science",
    year: 2015,
    source: "https://doi.org/10.1126/science.aac4716",
    note: "این همکاری پژوهشی ۱۰۰ مطالعهٔ منتشرشده در سه مجلهٔ روان‌شناسی را دوباره اجرا کرد. اندازهٔ اثر در اجراهای تازه به‌طور میانگین حدود نیمی از مقدار گزارش‌شده در مطالعات اصلی بود. برآورد تکرارپذیری به معیار انتخابی وابسته بود؛ برای نمونه، معناداری آماری و شباهت اندازهٔ اثر دو پرسش متفاوت را پاسخ می‌دهند.",
    terms: [
      ["اندازهٔ اثر", "Effect size", "برآورد بزرگی یک تفاوت یا شدت یک رابطه."],
      ["تکرار مطالعه", "Replication", "اجرای دوبارهٔ مطالعه با داده‌های تازه برای بررسی پایداری یافته."],
    ],
    prompt: "برای مقایسهٔ مطالعهٔ اصلی و تکرار آن، چه اطلاعاتی علاوه بر معناداری آماری لازم دارید؟",
  },
  {
    id: "many-labs-2",
    title: "تکرار یک یافته در نمونه‌ها و محیط‌های مختلف",
    original: "Many Labs 2: Investigating Variation in Replicability Across Samples and Settings",
    authors: "Richard A. Klein, Michelangelo Vianello, Fred Hasselman, et al.",
    journal: "Advances in Methods and Practices in Psychological Science",
    year: 2018,
    source: "https://doi.org/10.1177/2515245918810225",
    note: "پژوهشگران برای تکرار ۲۸ یافتهٔ روان‌شناسی، پروتکل‌ها را پیش‌ثبت و آن‌ها را در نمونه‌هایی از ۳۶ کشور و قلمرو اجرا کردند. در این مجموعه، تفاوت اندازهٔ اثر میان یافته‌های بررسی‌شده از تفاوت‌های مرتبط با نمونه یا محیط بیشتر بود. هر یافته باید جداگانه تفسیر شود؛ برخی از آن‌ها در نمونه‌های مختلف ناهمگونی نشان دادند.",
    terms: [
      ["ناهمگونی", "Heterogeneity", "تفاوت برآورد یک اثر میان نمونه‌ها یا محیط‌های مختلف."],
      ["پروتکل پژوهش", "Research protocol", "طرح مکتوب اجرای مطالعه، شامل روش گردآوری داده و مراحل تحلیل."],
    ],
    prompt: "اگر میانگین اثر کوچک باشد ولی نتایج نمونه‌ها با هم فرق کنند، چه توضیح‌هایی را باید بررسی کرد؟",
  },
  {
    id: "preregistration",
    title: "پیش‌ثبت پژوهش و طرح تحلیل",
    original: "The preregistration revolution",
    authors: "Brian A. Nosek, Charles R. Ebersole, Alexander C. DeHaven, and David T. Mellor",
    journal: "Proceedings of the National Academy of Sciences",
    year: 2018,
    source: "https://www.pnas.org/doi/10.1073/pnas.1708274114",
    note: "پیش‌ثبت یعنی پرسش‌ها و شیوهٔ تحلیل را پیش از دیدن نتیجه‌ها ثبت کنیم. این کار به خواننده کمک می‌کند تحلیل‌هایی را که برای آزمودن یک پیش‌بینی طراحی شده‌اند از الگوهایی که بعداً در داده‌ها پیدا شده‌اند تشخیص دهد. هر دو روش در پژوهش جای خود را دارند.",
    terms: [
      ["پیش‌ثبت", "Preregistration", "ثبت تاریخ‌دار پرسش‌ها و شیوهٔ تحلیل پیش از مشاهدهٔ نتایج."],
      ["تحلیل اکتشافی", "Exploratory analysis", "بررسی داده‌ها برای یافتن الگوها و شکل دادن به فرضیه‌های تازه."],
      ["تحلیل تأییدی", "Confirmatory analysis", "آزمودن یک فرضیه با روش تحلیلی که پیش از دیدن نتیجه تعیین شده است."],
    ],
    prompt: "اگر پس از مشاهدهٔ داده‌ها الگوی تازه‌ای پیدا کردید، آن را چگونه گزارش می‌کنید و با چه داده‌ای دوباره می‌آزمایید؟",
  },
];

export const READING_TITLES = Object.fromEntries(READINGS.map(({ id, title }) => [id, title]));

export function researchReadingLink(id) {
  return id && h("a", { class: "btn ghost small", href: `#guide/research/${encodeURIComponent(id)}` },
    READING_TITLES[id]);
}

function reading(item, selected, learner) {
  return h("details", { class: "card", open: item.id === selected }, h("summary", {}, item.title), h("div", { class: "stack" },
    h("h2", { dir: "ltr", lang: "en" }, item.original),
    h("p", { dir: "ltr", lang: "en" }, `${item.authors} · ${item.journal}`),
    h("small", { class: "muted" }, `سال انتشار ${fa(item.year)}`),
    h("p", {}, item.note),
    h("h3", {}, "اصطلاحات پژوهش"),
    h("dl", { class: "rows" }, item.terms.map(([term, english, explanation]) => h("div", {},
      h("dt", {}, term, " · ", h("bdi", { lang: "en", dir: "ltr" }, english)),
      h("dd", {}, explanation)))),
    h("h3", {}, "پرسش برای بحث"), h("p", {}, item.prompt),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: item.source, target: "_blank", rel: "noopener noreferrer" }, "مقالهٔ اصلی"),
      learner && studyProgressButton(item.id))));
}

export async function renderResearchReadings(view, selected, learner) {
  const panel = h("section", { class: "stack", "aria-label": "مقاله‌ها" },
    READINGS.map((item) => reading(item, selected, learner)));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مطالعهٔ پژوهش‌های روان‌شناسی"),
    h("p", {}, "یادداشت‌های فارسی، اصطلاحات و پرسش‌های بحث دربارهٔ روش‌های پژوهش."),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما"),
      learner && h("a", { class: "btn ghost small", href: "#workshops/research" }, "گروه‌های مطالعهٔ پژوهش"),
      h("a", { class: "btn ghost small", href: "#guide/mentors" }, "فهرست راهنمایان آموزشی"))),
  panel);
  if (learner) await showStudyProgress(panel);
}
