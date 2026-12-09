import { fa, h } from "./lib.js";

const ROUNDS = [
  {
    code: "short",
    label: "کوتاه، با همراهی بزرگسال",
    title: "راهی کتابخانه",
    cards: ["چتر", "کتاب", "کلید"],
    choices: ["کلید", "کلاه", "چتر", "لیوان", "کتاب"],
    prompt: "اگر این سه چیز را در یک داستان کنار هم بگذارید، چه داستانی می‌سازید؟",
  },
  {
    code: "long",
    label: "بلندتر، برای بزرگسالان",
    title: "آماده‌کردن عصرانه",
    cards: ["قوری", "سینی", "بشقاب", "دستمال", "خرما"],
    choices: ["سیب", "سینی", "قاشق", "خرما", "بشقاب", "قوری", "دستمال"],
    prompt: "کدام کلمه‌ها را با تصویرسازی یا دسته‌بندی آسان‌تر به خاطر آوردید؟",
  },
];

const button = (label, onclick) => h("button", { type: "button", class: "btn ghost small", onclick }, label);

export function renderMemoryActivity(view, choice) {
  const panel = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "تمرین توجه و یادآوری"),
    h("a", { class: "btn ghost small", href: "#guide/play" }, "بازگشت به بازی‌ها")), panel);

  function show(title, ...content) {
    const heading = h("h2", { tabindex: -1 }, title);
    panel.replaceChildren(heading, ...content);
    heading.focus();
  }

  function menu() {
    show("یک تمرین را انتخاب کنید", h("div", { class: "row" },
      ROUNDS.map((round) => button(round.label, () => preview(round)))));
  }

  function preview(round) {
    show(round.title, h("p", {}, "به کلمه‌ها نگاه کنید. وقتی آماده بودید، کارت‌ها را پنهان کنید."),
      h("ul", { class: "docs" }, round.cards.map((card) => h("li", {}, card))),
      h("div", { class: "row" }, button("پنهان کردن کارت‌ها", () => choose(round)), button("انتخاب تمرین", menu)));
  }

  function choose(round) {
    const chosen = new Set();
    const status = h("p", { role: "status" });
    const compare = button("مقایسهٔ کارت‌ها", () => {
      const list = (title, cards) => h("section", { class: "stack" },
        h("h3", {}, title), h("ul", { class: "docs" }, cards.map((card) => h("li", {}, card))));
      show("مرور انتخاب‌ها", h("div", { class: "directory-grid" },
        list("انتخاب‌های شما", [...chosen]), list("کارت‌های آغاز تمرین", round.cards)),
        h("p", {}, round.prompt), h("div", { class: "row" },
          button("تمرین دوباره", () => preview(round)), button("انتخاب تمرین", menu)));
    });
    const controls = round.choices.map((card) => {
      const control = button(card, () => {
        if (chosen.has(card)) chosen.delete(card);
        else if (chosen.size < round.cards.length) chosen.add(card);
        control.setAttribute("aria-pressed", String(chosen.has(card)));
        refresh();
      });
      control.setAttribute("aria-pressed", "false");
      return control;
    });
    function refresh() {
      status.textContent = `${fa(chosen.size)} از ${fa(round.cards.length)} کارت انتخاب شده`;
      const ready = chosen.size === round.cards.length;
      compare.disabled = !ready;
      controls.forEach((control, index) => {
        control.disabled = ready && !chosen.has(round.choices[index]);
      });
    }
    refresh();
    show("کلمه‌هایی را که به یاد دارید انتخاب کنید", status,
      h("div", { role: "group", "aria-label": "کارت‌های انتخابی", class: "row" }, controls),
      h("div", { class: "row" }, compare, button("مشاهدهٔ دوبارهٔ کارت‌ها", () => preview(round))));
  }

  const selected = ROUNDS.find((round) => round.code === choice);
  if (selected) preview(selected);
  else menu();
}
