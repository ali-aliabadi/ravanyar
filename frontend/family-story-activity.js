import { fa, h } from "./lib.js";

const TURNS = [
  {
    person: "نوبت کودک",
    prompt: "آوا و نیما می‌خواهند با هم چیزی درست کنند. چه بسازند؟",
    choices: [
      ["نشانهٔ کتاب", "آوا و نیما تصمیم گرفتند یک نشانهٔ کتاب بسازند."],
      ["نقشهٔ باغ", "آوا و نیما تصمیم گرفتند نقشهٔ یک باغ خیالی را بکشند."],
    ],
  },
  {
    person: "نوبت بزرگسال",
    prompt: "هنگام کار، چه اتفاقی می‌افتد؟",
    choices: [
      ["یک مداد برای دو نفر", "هر دو می‌خواستند از تنها مداد روی میز استفاده کنند."],
      ["دو پیشنهاد متفاوت", "آوا یک طرح پیشنهاد داد و نیما طرح دیگری در ذهن داشت."],
    ],
  },
  {
    person: "نوبت کودک",
    prompt: "چطور تصمیم بگیرند که کار را با هم ادامه دهند؟",
    choices: [
      ["به نوبت امتحان کنند", "به نوبت ایده‌هایشان را روی کاغذ امتحان کردند و کنار هم به نتیجه نگاه کردند."],
      ["یک ایدهٔ مشترک بسازند", "هر کدام به پیشنهاد دیگری گوش داد و با هم تصمیم گرفتند بخشی از هر دو ایده را امتحان کنند."],
    ],
  },
];

export function renderFamilyStory(view) {
  const panel = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "داستان دونفره"),
    h("a", { class: "btn ghost small", href: "#guide/play" }, "بازگشت به بازی‌ها")), panel);

  function show(title, ...content) {
    const heading = h("h2", { tabindex: -1 }, title);
    panel.replaceChildren(heading, ...content);
    heading.focus();
  }

  function play(passages = []) {
    const turn = TURNS[passages.length];
    if (!turn) {
      show("داستان شما", ...passages.map((passage) => h("p", {}, passage)),
        h("p", {}, "با هم گفت‌وگو کنید. کدام بخش داستان به هر دو نفر فرصت داد نظرشان را بگویند؟"),
        h("button", { type: "button", class: "btn ghost small", onclick: () => play() }, "ساختن داستان تازه"));
      return;
    }
    show(turn.person, h("p", { class: "muted" }, `گام ${fa(passages.length + 1)} از ${fa(TURNS.length)}`),
      passages.length === 0 && h("p", {}, "یک دستگاه را با هم استفاده کنید و گزینه‌ها را به نوبت بخوانید."),
      passages.length > 0 && h("p", {}, passages.at(-1)), h("p", {}, turn.prompt),
      h("div", { class: "row" }, turn.choices.map(([label, passage]) => h("button", {
        type: "button", class: "btn ghost small", onclick: () => play([...passages, passage]),
      }, label))));
  }

  play();
}
