import { fa, h } from "./lib.js";

const STORIES = {
  family: {
    label: "بازی همراه کودک",
    scenes: [
      {
        story: "سارا با دوستی قرار داشت در زنگ تفریح نقاشی کند. دوستش امروز نیامده است. سارا کمی به صندلی خالی نگاه می‌کند.",
        question: "سارا ممکن است چه احساسی داشته باشد؟",
        choices: [
          ["دلتنگی", "ممکن است دلش برای دوستش تنگ شده باشد. از روی یک نگاه، همهٔ احساس‌های او را نمی‌دانیم."],
          ["نگرانی", "ممکن است نگران باشد که چرا دوستش نیامده. می‌توان از سارا پرسید به چه چیزی فکر می‌کند."],
          ["چند احساس با هم", "ممکن است هم دلتنگ باشد و هم دوست داشته باشد نقاشی تازه‌ای شروع کند."],
        ],
      },
      {
        story: "سارا دو مداد رنگی کنار می‌گذارد و نقاشی را شروع می‌کند. یکی از هم‌کلاسی‌ها می‌پرسد می‌تواند کنارش بنشیند.",
        question: "سارا چه پاسخی می‌تواند بدهد؟",
        choices: [
          ["بیا کنارم بنشین", "اگر سارا از همراهی خوشحال می‌شود، می‌تواند جایی برای هم‌کلاسی‌اش باز کند."],
          ["اول کمی تنها نقاشی کنم؟", "اگر کمی خلوت می‌خواهد، می‌تواند خواسته‌اش را با مهربانی بیان کند."],
        ],
      },
    ],
    prompt: "با هم فکر کنید چه جمله‌ای کمک می‌کند قبل از حدس‌زدن احساس یک نفر از او بپرسیم.",
  },
  adult: {
    label: "تمرین بزرگسالان",
    scenes: [
      {
        story: "دوستی پس از دیدن پیام نوید جواب نمی‌دهد. نوید دوباره پیام را می‌خواند و متوجه می‌شود که دستش را محکم دور گوشی گرفته است.",
        question: "نوید از چه راهی می‌تواند موقعیت را بررسی کند؟",
        choices: [
          ["به احساس خودش توجه کند", "او می‌تواند به احساسش یک نام موقت بدهد و ببیند آیا نگران، دلخور یا منتظر است."],
          ["مشاهده را از حدس جدا کند", "نوید می‌داند هنوز پاسخی نیامده است. دلیل سکوت دوستش هنوز روشن نیست."],
        ],
      },
      {
        story: "چند ساعت بعد هنوز جوابی نیامده است. نوید می‌خواهد بداند قرار فردا برقرار است یا نه.",
        question: "کدام پاسخ می‌تواند به روشن شدن قرار کمک کند؟",
        choices: [
          ["یک سؤال روشن بپرسد", "پیامی مانند «برای برنامه‌ریزی فردا، می‌توانی بگویی قرارمان برقرار است؟» نیاز نوید را روشن می‌کند."],
          ["برای پاسخ وقت بگذارد", "اگر هنوز برای برنامه‌ریزی وقت دارد، می‌تواند تصمیم بگیرد چه زمانی دوباره موضوع را بررسی کند."],
        ],
      },
    ],
    prompt: "یک مشاهده، یک حدس و یک درخواست روشن را از داستان نوید جدا کنید.",
  },
};

export function renderEmotionsActivity(view, choice) {
  const panel = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "داستان احساس‌ها"),
    h("a", { class: "btn ghost small", href: "#guide/play" }, "بازگشت به بازی‌ها")), panel);

  const button = (label, onClick) => h("button", { type: "button", class: "btn ghost", onclick: onClick }, label);

  function show(title, focus, ...content) {
    const heading = h("h2", { tabindex: -1 }, title);
    panel.replaceChildren(heading, ...content);
    if (focus) heading.focus();
  }

  function menu(focus = false) {
    show("یک مسیر را انتخاب کنید", focus,
      h("p", {}, "در مسیر کودک، داستان را با همراهی یک بزرگسال بخوانید و دربارهٔ گزینه‌ها حرف بزنید."),
      h("div", { class: "row" }, Object.values(STORIES).map((story) => button(story.label, () => step(story, 0)))));
  }

  function step(story, index) {
    const scene = story.scenes[index];
    const hasNext = index + 1 < story.scenes.length;
    const progress = h("small", { class: "muted" }, `بخش ${fa(index + 1)} از ${fa(story.scenes.length)}`);
    function advance() {
      if (hasNext) return step(story, index + 1);
      const restart = button("انتخاب مسیر دیگر", () => menu(true));
      show("برای گفت‌وگو", true, h("p", {}, story.prompt), h("div", {}, restart));
    }
    const choices = scene.choices.map(([label, feedback]) => button(label, () => {
      const next = button(hasNext ? "ادامهٔ داستان" : "پایان داستان", advance);
      show(label, true, progress, h("p", {}, feedback), h("div", {}, next));
    }));
    const options = h("div", { class: "row" }, choices);
    show(scene.question, true, progress, h("p", {}, scene.story), options);
  }

  if (Object.hasOwn(STORIES, choice)) step(STORIES[choice], 0);
  else menu();
}
