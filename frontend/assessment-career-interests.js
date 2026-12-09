import { fa, field, h } from "./lib.js";

export const CAREER_INTERESTS_HASH = "#record/assessments/career-interests";

const PAPER_FORM = "https://www.onetcenter.org/dl_tools/ipsf/Interest_Profiler.pdf";
const MANUAL = "https://www.onetcenter.org/reports/IP_Manual.html";
const AREAS = [
  ["Realistic", "عملی"],
  ["Investigative", "پژوهشی"],
  ["Artistic", "هنری"],
  ["Social", "اجتماعی"],
  ["Enterprising", "کارآفرینانه"],
  ["Conventional", "ساختاریافته"],
];

const publisherLink = (href, label) => h("a", {
  class: "btn ghost small", href, target: "_blank", rel: "noopener noreferrer",
}, label);

export function renderCareerInterests(view) {
  const result = h("section", { class: "card stack", "aria-live": "polite", hidden: true });
  const form = h("form", { class: "card stack", autocomplete: "off" });
  const counts = () => h("input", { type: "number", inputmode: "numeric", min: 0, max: 5,
    step: 1, required: true, dir: "ltr" });
  const rows = AREAS.map(([english, persian]) => {
    const left = counts();
    const right = counts();
    const group = h("fieldset", { class: "stack" },
      h("legend", {}, persian, " · ", h("bdi", { lang: "en" }, english)),
      h("div", { class: "row" }, field("ستون چپ", left), field("ستون راست", right)));
    return { persian, left, right, group };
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
    const scores = rows.map(({ persian, left, right }) => (
      { persian, value: left.valueAsNumber + right.valueAsNumber }
    )).sort((first, second) => second.value - first.value);
    result.replaceChildren(h("h2", { tabindex: -1 }, "نمره‌های علاقهٔ شغلی"),
      h("ul", { class: "docs" }, scores.map(({ persian, value }) => h("li", {},
        h("span", {}, persian), h("meter", { min: 0, max: 10, value, "aria-label": persian }),
        h("span", {}, `${fa(value)} از ${fa(10)}`)))),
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
