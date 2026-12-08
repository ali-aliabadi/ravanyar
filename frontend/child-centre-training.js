import { h } from "./lib.js";

const ACTIVITIES = [
  {
    title: "گوش دادن پیش از شروع بازی گروهی",
    role: "تمرین مربی",
    objective: "تمرین گوش دادن و بازگویی حرف کودک با زبانی ساده.",
    story: "کودکی کنار گروه ایستاده است. وقتی دعوتش می‌کنید به بازی بپیوندد، می‌گوید هنوز نمی‌داند چه کار باید بکند.",
    choices: [
      ["بپرسم دوست دارد اول بازی را تماشا کند یا با هم شروع کنیم.",
        "می‌توانید اول حرف کودک را بازگو کنید تا مطمئن شوید درست فهمیده‌اید. انتخاب ساده، راهی برای مشارکت در تصمیم فراهم می‌کند."],
      ["به او بگویم همهٔ بچه‌های دیگر از بازی لذت می‌برند.",
        "گفتن تجربهٔ دیگران، ابهام کودک دربارهٔ شروع بازی را روشن نمی‌کند. یک توضیح کوتاه و فرصتی برای سؤال می‌تواند مفید باشد."],
    ],
    source: "https://www.unicef.org/parenting/child-care/9-tips-for-better-communication",
    sourceLabel: "راهنمای گفت‌وگو با کودکان، یونیسف",
  },
  {
    title: "انتشار گزارشی از فعالیت مرکز",
    role: "تمرین مدیر مرکز",
    objective: "شناخت تفاوت میان ثبت یک فعالیت و اجازهٔ انتشار تصویر کودک.",
    story: "یکی از کارکنان می‌خواهد برای معرفی کارگاه، تصویر قابل‌شناسایی کودکان را در صفحهٔ عمومی مرکز منتشر کند. رضایت برای انتشار عمومی بررسی نشده است.",
    choices: [
      ["انتشار را متوقف کنم و مجوز همین استفاده را بررسی کنم.",
        "پیش از انتشار، مخاطب و محل انتشار را روشن کنید و مطابق سیاست مرکز نظر کودک و رضایت آگاهانهٔ لازم را بررسی کنید. برای معرفی فعالیت می‌توانید از تصویری بدون افراد قابل‌شناسایی استفاده کنید."],
      ["چون عکس را خود مرکز گرفته است آن را منتشر کنم.",
        "اینکه مرکز عکس را گرفته، مجوز انتشار آن را مشخص نمی‌کند. ابتدا شرایط استفاده و خطرهای قابل‌شناسایی بودن کودکان را بررسی کنید."],
    ],
    source: "https://www.unicef.org/media/reporting-guidelines",
    sourceLabel: "اصول اخلاقی انتشار دربارهٔ کودکان، یونیسف",
  },
];

function activity(item) {
  const feedback = h("p", { class: "learning-text", role: "status" });
  const choices = item.choices.map(([label, explanation]) => h("button", {
    type: "button", class: "btn ghost small", onclick: () => { feedback.textContent = explanation; },
  }, label));
  const card = h("details", { class: "card" }, h("summary", {}, item.title),
    h("div", { class: "stack" }, h("small", { class: "muted" }, item.role), h("p", {}, item.objective),
      h("p", {}, item.story), h("div", { class: "row", role: "group", "aria-label": "پاسخ‌های پیشنهادی" }, choices),
      feedback, h("div", {}, h("a", { class: "link", href: item.source, target: "_blank", rel: "noopener noreferrer" }, item.sourceLabel))));
  card.addEventListener("toggle", () => { if (!card.open) feedback.textContent = ""; });
  return card;
}

export function renderChildCentreTraining(view) {
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "تمرین کارکنان مراکز کودک"),
    h("p", {}, "موقعیت‌های ساختگی برای تمرین گفت‌وگو و حفاظت از حریم خصوصی کودکان."),
    h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما")),
  h("section", { class: "stack", "aria-label": "تمرین‌های کارکنان" }, ACTIVITIES.map(activity)));
}
