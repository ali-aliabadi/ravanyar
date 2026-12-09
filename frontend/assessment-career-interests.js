import { fa, field, h } from "./lib.js";

export const CAREER_INTERESTS_HASH = "#record/assessments/career-interests";
export const CAREER_INSTRUMENT = "O*NET Interest Profiler Short Form";
export const CAREER_EDITION = "Paper v1";

const PAPER_FORM = "https://www.onetcenter.org/dl_tools/ipsf/Interest_Profiler.pdf";
const MANUAL = "https://www.onetcenter.org/reports/IP_Manual.html";
export const CAREER_AREAS = [
  ["realistic", "Realistic", "عملی"],
  ["investigative", "Investigative", "پژوهشی"],
  ["artistic", "Artistic", "هنری"],
  ["social", "Social", "اجتماعی"],
  ["enterprising", "Enterprising", "کارآفرینانه"],
  ["conventional", "Conventional", "ساختاریافته"],
];

const publisherLink = (href, label) => h("a", {
  class: "btn ghost small", href, target: "_blank", rel: "noopener noreferrer",
}, label);

export function careerScoreList(scores) {
  const areas = [...CAREER_AREAS].sort(([first], [second]) => scores[second] - scores[first]);
  return h("ul", { class: "docs" }, areas.map(([key, , label]) => h("li", {},
    h("span", {}, label),
    h("meter", { min: 0, max: 10, value: scores[key], "aria-label": label }),
    h("span", {}, `${fa(scores[key])} از ${fa(10)}`))));
}

export function renderCareerInterests(view) {
  const result = h("section", { class: "card stack", "aria-live": "polite", hidden: true });
  const form = h("form", { class: "card stack", autocomplete: "off" });
  const counts = () => h("input", { type: "number", inputmode: "numeric", min: 0, max: 5,
    step: 1, required: true, dir: "ltr" });
  const rows = CAREER_AREAS.map(([key, english, persian]) => {
    const left = counts();
    const right = counts();
    const group = h("fieldset", { class: "stack" },
      h("legend", {}, persian, " · ", h("bdi", { lang: "en" }, english)),
      h("div", { class: "row" }, field("ستون چپ", left), field("ستون راست", right)));
    return { key, left, right, group };
  });
  form.append(...rows.map(({ group }) => group), h("div", { class: "row" },
    h("button", { class: "btn primary small", type: "submit" }, "محاسبهٔ نمره‌ها"),
    h("button", { class: "btn ghost small", type: "reset" }, "پاک کردن پاسخ‌ها")));

  function clearResult() {
    result.replaceChildren();
    result.hidden = true;
  }

  form.addEventListener("input", clearResult);
  form.addEventListener("reset", clearResult);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const scores = Object.fromEntries(rows.map(({ key, left, right }) =>
      [key, left.valueAsNumber + right.valueAsNumber]));
    result.replaceChildren(h("h2", { tabindex: -1 }, "نمره‌های علاقهٔ شغلی"),
      careerScoreList(scores),
      h("p", { class: "muted" }, "برای نمره‌های برابر، ببینید فعالیت‌های کدام حوزه بیشتر برایتان جالب است."));
    result.hidden = false;
    result.querySelector("h2")?.focus();
  });

  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "شناخت علاقه‌های شغلی"),
    h("a", { class: "btn ghost small", href: "#record/assessments" }, "بازگشت به ارزیابی‌ها")),
  h("section", { class: "card stack" }, h("h2", { lang: "en", dir: "ltr" }, "O*NET® Interest Profiler Short Form"),
    h("p", {}, "نسخهٔ کاغذی انگلیسی را باز کنید. در هر بخش، تعداد فعالیت‌های علامت‌خورده در دو ستون را جداگانه وارد کنید. برای ستون بدون علامت، صفر بنویسید."),
    h("p", { class: "muted" }, "این نمره‌ها برای بررسی علاقه‌های شغلی‌اند. پاسخ‌ها و نمره‌ها در این صفحه و در مرورگر شما می‌مانند."),
    h("small", {}, "منبع ابزار: برنامهٔ اکتشاف شغلی وزارت کار ایالات متحده و مرکز ملی توسعهٔ O*NET."),
    h("div", { class: "row" }, publisherLink(PAPER_FORM, "فرم اصلی انگلیسی"),
      publisherLink(MANUAL, "راهنمای فنی و شواهد اعتبار"))), form, result);
}
