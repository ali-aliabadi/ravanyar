import { h } from "./lib.js";

const TOPICS = [
  ["سیاست مکتوب", "با هم مرور کردیم که خانواده‌ها و کارکنان از کجا می‌توانند سیاست حفاظت از کودکان را پیدا کنند."],
  ["نقش کارکنان", "در یک مثال ساختگی مشخص کردیم چه کسی نگرانی را می‌شنود و چه کسی پیگیری را بر عهده دارد."],
  ["رویه‌های روزمره", "در یک موقعیت ساختگی مسیر داخلی مطرح کردن نگرانی را از ابتدا تا پیگیری مرور کردیم."],
  ["بازبینی و پیگیری", "مشخص کردیم چه زمانی دوباره شیوه‌های کار را مرور می‌کنیم و چه کسی جلسهٔ مرور را هماهنگ می‌کند."],
];

export function renderChildCentreReview(view) {
  const prompts = TOPICS.map(([topic, prompt]) => h("label", { class: "check" },
    h("input", { type: "checkbox", autocomplete: "off" }), h("span", {}, h("strong", {}, `${topic} — `), prompt)));
  const reset = h("button", { type: "reset", class: "btn ghost small" }, "پاک کردن علامت‌ها");
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, "آمادگی برای مرور شیوه‌های مرکز"),
    h("p", {}, "برای گفت‌وگوی آموزشی کارکنان. پس از مرور هر موضوع، آن را علامت بزنید. علامت‌ها فقط تا وقتی این صفحه باز است می‌مانند."),
    h("a", { class: "btn ghost small", href: "#guide/child-centres" }, "بازگشت به تمرین‌ها")),
  h("form", { class: "card stack", onsubmit: (event) => event.preventDefault() },
    h("h2", {}, "موضوع‌های گفت‌وگو"), prompts, h("div", { class: "row" }, reset)),
  h("p", { class: "muted" }, "تمرین گفت‌وگو دربارهٔ حفاظت از کودکان. استاندارد کامل را در منبع بخوانید. ",
    h("a", {
      class: "link", target: "_blank", rel: "noopener noreferrer",
      href: "https://www.keepingchildrensafe.global/international-child-safeguarding-standards/",
    }, "Keeping Children Safe")));
}
