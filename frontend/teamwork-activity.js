import { h } from "./lib.js";

const SITUATIONS = [
  {
    title: "یک مقوا برای دو کار",
    setup: "دو هم‌گروهی می‌خواهند با یک تکه مقوا، هم پل بسازند و هم برای پل تابلو درست کنند.",
    steps: [
      "بپرسیم برای پل و تابلو چه اندازه مقوا لازم است.",
      "دو راه پیشنهاد کنیم. مقوا را تقسیم کنیم یا برای یکی از کارها کاغذ پیدا کنیم.",
      "با هم یکی از راه‌ها را امتحان کنیم و ببینیم هر دو کار پیش می‌رود.",
    ],
    prompt: "اگر مقوا برای هر دو کار کافی نبود، چه چیز دیگری در کلاس می‌توانست به گروه کمک کند؟",
  },
  {
    title: "یک نوبت برای دو بازی",
    setup: "در زنگ تفریح گروه فقط برای یک بازی وقت دارد. بعضی‌ها بازی آرام می‌خواهند و بعضی‌ها دوست دارند بدوند.",
    steps: [
      "بگذاریم هر نفر بگوید چه بازی‌ای دوست دارد و چرا.",
      "یک بازی تازه پیشنهاد کنیم که هم نوبت آرام داشته باشد و هم نوبت پرتحرک.",
      "برای یک نوبت امتحان کنیم و بعد از همه بپرسیم چه تغییری لازم است.",
    ],
    prompt: "اگر یکی از دوستان نتوانست بدود، چه تغییری همه را در بازی نگه می‌دارد؟",
  },
];

const button = (label, onclick, disabled = false) =>
  h("button", { type: "button", class: "btn ghost small", onclick, disabled }, label);

export function renderTeamworkActivity(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "تمرین همکاری"),
    h("a", { class: "btn ghost small", href: "#guide/play" }, "بازگشت به بازی‌ها")), panel);

  function menu(focus = false) {
    const title = h("h2", { tabindex: -1 }, "یک موقعیت را انتخاب کنید");
    panel.replaceChildren(title, h("p", {}, "با همراهی یک بزرگسال، موقعیت را بخوانید و با هم دربارهٔ ترتیب گام‌ها تصمیم بگیرید."),
      h("div", { class: "row" }, SITUATIONS.map((situation) => button(situation.title, () => arrange(situation)))));
    if (focus) title.focus();
  }

  function arrange(situation) {
    const { title, setup, steps } = situation;
    const order = [];
    const heading = h("h2", { tabindex: -1 }, title);
    const chosen = h("div", { class: "stack", "aria-live": "polite" });
    const choices = [2, 0, 1].map((index) => {
      const control = button(steps[index], () => {
        if (order.includes(index)) return;
        order.push(index);
        refresh();
        const next = choices.find(({ button: option }) => !option.disabled);
        if (next) next.button.focus();
        else review.focus();
      });
      return { index, button: control };
    });
    const undo = button("برداشتن گام آخر", () => {
      const index = order.pop();
      refresh();
      choices.find((choice) => choice.index === index)?.button.focus();
    });
    const review = button("دیدن یک ترتیب پیشنهادی", () => {
      const end = h("h2", { tabindex: -1 }, "مرور ترتیب‌ها");
      const sequence = (name, entries) => h("section", { class: "stack" }, h("h3", {}, name),
        h("ol", { class: "steps stack" }, entries.map((step) => h("li", {}, step))));
      panel.replaceChildren(end, h("div", { class: "directory-grid" },
        sequence("ترتیب گروه شما", order.map((index) => steps[index])),
        sequence("یک ترتیب پیشنهادی", steps)),
        h("p", {}, situation.prompt),
        h("div", { class: "row" }, button("تمرین دوباره", () => arrange(situation)),
          button("موقعیت دیگر", () => menu(true))));
      end.focus();
    });

    function refresh() {
      for (const choice of choices) choice.button.disabled = order.includes(choice.index);
      undo.disabled = order.length === 0;
      review.disabled = order.length !== steps.length;
      chosen.replaceChildren(h("h3", {}, "ترتیب گروه شما"),
        order.length ? h("ol", { class: "steps stack" }, order.map((index) => h("li", {}, steps[index])))
          : h("p", { class: "muted" }, "نخستین گام را انتخاب کنید."));
    }

    panel.replaceChildren(heading, h("p", {}, setup),
      h("div", { class: "stack" }, choices.map((choice) => choice.button)), chosen,
      h("div", { class: "row" }, undo, review, button("موقعیت دیگر", () => menu(true))));
    refresh();
    heading.focus();
  }

  menu();
}
