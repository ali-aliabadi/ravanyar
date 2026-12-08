import { api, busy, confirmAction, fa, faDateTime, field, h } from "./lib.js";
import { certificatePrintControls } from "./print-certificate.js";

const PROGRESS = "/me/child-centre-training";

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

const CHECKS = [
  {
    module: "communication", edition: "communication-1", title: "سنجش گوش دادن و گفت‌وگو",
    questions: [
      ["کودک می‌گوید شروع بازی را نمی‌فهمد. کدام پاسخ حرف او را بازگو می‌کند؟", [
        "می‌گویی شروع بازی روشن نیست. دوست داری مرحلهٔ اول را با هم مرور کنیم؟",
        "بقیهٔ بچه‌ها بازی را فهمیده‌اند، تو هم زود یاد می‌گیری.",
        "اول وارد بازی شو. بعداً دربارهٔ روش بازی حرف می‌زنیم.",
      ]],
      ["اگر کودک هنوز آمادهٔ پیوستن نیست، کدام پاسخ به او فرصت انتخاب می‌دهد؟", [
        "زمانی برای تماشا نیست و همه باید هم‌زمان شروع کنند.",
        "دوست داری اول تماشا کنی یا با کمک من بازی را شروع کنی؟",
        "از بقیه می‌پرسم آیا باید همین حالا همراهشان شوی.",
      ]],
    ],
  },
  {
    module: "privacy", edition: "privacy-1", title: "سنجش حریم خصوصی در انتشار",
    questions: [
      ["تصویری برای آلبوم داخلی مرکز گرفته شده است. پیش از انتشار عمومی چه چیزی باید بررسی شود؟", [
        "فقط اندازهٔ تصویر را برای صفحهٔ عمومی تنظیم کنم.",
        "مجوز همین انتشار و اینکه چه کسانی تصویر را خواهند دید.",
        "چون مرکز عکس را گرفته، همان اجازه برای انتشار عمومی کافی است.",
      ]],
      ["برای معرفی وسایل کارگاه، کدام تصویر اطلاعات شناسایی کودکان را کمتر در معرض انتشار قرار می‌دهد؟", [
        "عکسی از وسایل روی میز، بدون کودک، برچسب نام یا اطلاعات قابل‌شناسایی.",
        "عکس گروهی شرکت‌کنندگان با نام زیر هر چهره.",
        "تصویری از دفتر حضور و غیاب در کنار وسایل کارگاه.",
      ]],
    ],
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

function learningCheck(item, initial, updateRecordLink) {
  const path = `${PROGRESS}/${item.module}`;
  const status = h("p", { role: "status" });
  const score = h("p", { role: "status" });
  const fields = item.questions.map(([question, answers]) => {
    const select = h("select", { required: true }, h("option", { value: "" }, "انتخاب پاسخ"),
      answers.map((answer, index) => h("option", { value: ["a", "b", "c"][index] }, answer)));
    return { select, node: field(question, select) };
  });
  const submit = h("button", { class: "btn primary small", type: "submit" }, "بررسی پاسخ‌ها");
  const clear = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
    if (!await confirmAction("حذف تکمیل", "تاریخ تکمیل این بخش از حساب شما حذف می‌شود.", "حذف تکمیل")
        || !clear.isConnected) return;
    await busy(clear, async () => {
      await api("DELETE", path);
      if (clear.isConnected) {
        update(null);
        score.replaceChildren();
      }
    });
  } }, "حذف تکمیل");

  function update(completedAt) {
    status.replaceChildren(completedAt ? "تکمیل شد در " : "در انتظار تکمیل",
      ...(completedAt ? [h("time", { datetime: completedAt }, faDateTime(completedAt))] : []));
    clear.hidden = !completedAt;
    updateRecordLink(item.module, Boolean(completedAt));
  }
  update(initial?.completed_at);
  const form = h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    busy(submit, async () => {
      const result = await api("POST", path, {
        edition: item.edition, answers: fields.map(({ select }) => select.value),
      });
      if (!form.isConnected) return;
      score.textContent = `${fa(result.score)} پاسخ درست از ${fa(result.total)} پرسش`;
      update(result.completed_at);
    });
  } }, fields.map(({ node }) => node),
  h("p", { class: "muted" }, "هنگام پاسخ درست به همهٔ پرسش‌ها، تاریخ تکمیل خصوصی در حساب شما ذخیره می‌شود."),
  h("div", { class: "row" }, submit, clear), score);
  return h("details", { class: "card" }, h("summary", {}, item.title), status, form);
}

export async function renderChildCentreTraining(view) {
  const checks = h("section", { class: "stack", "aria-label": "سنجش یادگیری" });
  const certificate = h("a", { class: "btn ghost small", href: "#guide/child-centres/record", hidden: true }, "گواهی تکمیل تمرین");
  const completed = new Set();
  function updateRecordLink(module, done) {
    if (done) completed.add(module);
    else completed.delete(module);
    certificate.hidden = completed.size !== CHECKS.length;
  }
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "تمرین کارکنان مراکز کودک"),
    h("p", {}, "موقعیت‌های ساختگی برای تمرین گفت‌وگو و حفاظت از حریم خصوصی کودکان."),
    h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما"), certificate),
  h("section", { class: "stack", "aria-label": "تمرین‌های کارکنان" }, ACTIVITIES.map(activity)), checks);
  const progress = await api("GET", PROGRESS);
  if (checks.isConnected) checks.replaceChildren(...CHECKS.map((item) =>
    learningCheck(item, progress.find((row) => row.module === item.module), updateRecordLink)));
}

export async function renderChildCentreRecord(view) {
  const section = h("article", { class: "card stack certificate" });
  const toolbar = h("div", { class: "hero" }, h("h1", {}, "گواهی تکمیل تمرین"),
    h("a", { class: "btn ghost small", href: "#guide/child-centres" }, "بازگشت به تمرین‌ها"));
  view.replaceChildren(toolbar, section);
  const record = await api("GET", `${PROGRESS}/record`);
  if (!section.isConnected) return;
  const controls = certificatePrintControls();
  toolbar.append(controls.toolbar);
  section.replaceChildren(h("h2", {}, "تکمیل تمرین‌های کارکنان مراکز کودک"),
    h("p", { class: "muted" }, "روان‌یار"), controls.printedName,
    h("p", {}, "تاریخ تکمیل سنجش‌های آموزشی ", h("time", { datetime: record.completed_at }, faDateTime(record.completed_at))),
    h("ul", { class: "docs" }, record.modules.map((row) => h("li", {},
      h("span", {}, CHECKS.find((item) => item.module === row.module)?.title),
      h("small", {}, `ویرایش ${fa(row.edition.split("-").at(-1))}`)))));
}
