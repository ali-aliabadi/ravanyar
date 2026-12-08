import { api, busy, confirmAction, field, h } from "./lib.js";

export const TOPICS = {
  communication: "گفت‌وگوی مؤثر",
  workload: "مدیریت حجم کار",
  teamwork: "همکاری تیمی",
};

export function trainingNeedsSurvey(program, invitation) {
  const panel = h("section", { class: "stack", "aria-live": "polite" });
  const title = h("h3", {}, "انتخاب موضوع آموزش");
  const finish = () => panel.replaceChildren(title, h("p", {}, "انتخاب شما به شمارش کلی اضافه شد."));
  if (program.needs_submitted) {
    finish();
    return panel;
  }
  const choice = h("select", { required: true }, h("option", { value: "" }, "یک موضوع را انتخاب کنید"),
    Object.entries(TOPICS).map(([value, label]) => h("option", { value }, label)));
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ثبت موضوع");
  const form = h("form", { class: "stack", onsubmit: async (event) => {
    event.preventDefault();
    const topic = choice.value;
    if (!await confirmAction("ثبت موضوع آموزش", TOPICS[topic], "ثبت موضوع") || !form.isConnected) return;
    await busy(save, async () => {
      await api("POST", "/workplace-programs/needs", { code: invitation, version: program.needs_version, topic });
      if (form.isConnected) finish();
    });
  } }, field("برای آموزش بعدی کدام موضوع را ترجیح می‌دهید؟", choice,
    "این سؤال اختیاری است. انتخاب شما بدون نام به شمارش کلی اضافه می‌شود و پس از ثبت قابل‌تغییر نیست."),
  h("div", {}, save));
  panel.append(title, form);
  return panel;
}

export function trainingNeedsReport(program) {
  const summary = h("summary", {}, "نتیجهٔ برنامه‌ریزی آموزش");
  const message = h("p", { role: "status" });
  const panel = h("details", {}, summary, message);
  panel.addEventListener("toggle", () => {
    message.replaceChildren();
    if (!panel.open) return;
    busy(summary, async () => {
      const report = await api("GET", `/admin/workplace-programs/${encodeURIComponent(program.id)}/needs-report`);
      if (!panel.isConnected || !panel.open) return;
      if (report.result === "leading") message.textContent = `موضوع پیشنهادی: ${TOPICS[report.topic]}`;
      else if (report.result === "tied") message.textContent = "چند موضوع به یک اندازه انتخاب شده‌اند.";
      else message.textContent = "پاسخ‌های هر گزینه به حداقل لازم برای نمایش نتیجه نرسیده‌اند.";
    });
  });
  return panel;
}
