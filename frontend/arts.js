import { chip, field, h } from "./lib.js";

const THEMES = { relationships: "روابط", grief: "سوگ", emotion: "هیجان" };
const WORKS = [
  {
    title: "هدیهٔ مغان", creator: "او. هنری", theme: "relationships", format: "داستان کوتاه",
    reading: "جیم و دلا هر کدام می‌خواهند محبتشان را با هدیه‌ای نشان دهند، بی‌آنکه از تصمیم طرف مقابل خبر داشته باشند. داستان فرصتی می‌دهد فکر کنیم بیان خواسته‌ها و شنیدن خواستهٔ طرف مقابل چه تفاوتی در یک رابطه ایجاد می‌کند.",
    source: "پروژهٔ گوتنبرگ", url: "https://www.gutenberg.org/ebooks/7256",
  },
  {
    title: "مهمانی باغ", creator: "کاترین منسفیلد", theme: "grief", format: "داستان کوتاه",
    reading: "خبر مرگ همسایه، لورا را میان شور مهمانی و اندوه خانواده‌ای نزدیک قرار می‌دهد. به واکنش کسانی توجه کنید که خبر یکسانی شنیده‌اند، ولی از جایگاه‌های متفاوتی به آن نگاه می‌کنند.",
    source: "پروژهٔ گوتنبرگ", url: "https://www.gutenberg.org/ebooks/1429",
  },
  {
    title: "شب پرستاره", creator: "ونسان ون‌گوگ", theme: "emotion", format: "نقاشی",
    reading: "خطوط چرخان آسمان در کنار شکل‌های ساکن روستا قرار گرفته‌اند. برای یک بیننده این تضاد می‌تواند آرام‌بخش باشد و برای دیگری حس حرکت یا ناآرامی ایجاد کند. نگاه کنید کدام بخش تصویر نخست توجه شما را جلب می‌کند.",
    source: "موزهٔ هنر مدرن نیویورک", url: "https://www.moma.org/collection/works/79802",
  },
];

export function renderArts(view) {
  const choice = h("select", {}, h("option", { value: "" }, "همهٔ موضوع‌ها"),
    Object.entries(THEMES).map(([value, label]) => h("option", { value }, label)));
  const collection = h("section", { class: "directory-grid", "aria-live": "polite" });
  function filter() {
    const selected = WORKS.filter((work) => !choice.value || work.theme === choice.value);
    collection.replaceChildren(...selected.map((work) => h("article", { class: "card stack" },
      h("div", {}, h("h2", {}, work.title), h("small", { class: "muted" }, `${work.creator}، ${work.format}`)),
      h("div", {}, chip(THEMES[work.theme])), h("p", {}, work.reading),
      h("div", {}, h("a", { class: "btn ghost small", href: work.url, target: "_blank",
        rel: "noopener noreferrer" }, `دیدن اثر در ${work.source}`)))));
  }
  choice.addEventListener("change", filter);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "هنر و روان‌شناسی"),
    h("a", { href: "#explore", class: "btn ghost small" }, "بازگشت به اکسپلور")),
    h("div", { class: "card" }, field("موضوع", choice)), collection);
  filter();
}
