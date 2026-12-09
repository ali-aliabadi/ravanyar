import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";
import { READING_TITLES, researchReadingLink } from "./research-readings.js";
import { STUDY_CASE_TITLES, studyCaseLink } from "./study-cases.js";

const NEXT_STEPS = {
  practice: "تمرین بیشتر",
  review_material: "مرور منابع آموزشی",
  objective_met: "هدف آموزشی این جلسه محقق شد",
};
const PROGRESS = {
  started: "شروع کردم", done: "انجام دادم", need_help: "به راهنمایی بیشتری نیاز دارم",
};

const materialOptions = (titles) => Object.entries(titles)
  .map(([value, label]) => h("option", { value }, label));

function materialLink(id) {
  if (Object.hasOwn(READING_TITLES, id)) return researchReadingLink(id);
  if (Object.hasOwn(STUDY_CASE_TITLES, id)) return studyCaseLink(id);
  return null;
}

export async function renderMentoringFeedback(view, identity, mentor) {
  const path = `/mentoring-requests/${encodeURIComponent(identity)}/feedback`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بازخورد آموزشی"),
    h("a", { class: "btn ghost small", href: "#guide/mentoring-requests" }, "بازگشت به درخواست‌های آموزشی")), panel);
  async function load() {
    const feedback = await api("GET", path);
    if (!panel.isConnected) return;
    const reading = materialLink(feedback.material);
    const current = feedback.next_step
      ? h("div", { class: "stack" }, h("p", { role: "status" }, NEXT_STEPS[feedback.next_step]),
        h("time", { datetime: feedback.published_at }, faDateTime(feedback.published_at)),
        reading && h("div", { class: "row" }, reading, !mentor && h("a", { class: "btn ghost small",
          href: "#planner/new/study" }, "برنامه‌ریزی مرور منبع")))
      : h("p", { class: "muted" }, "هنوز بازخوردی ثبت نشده است.");
    if (!mentor) {
      const choice = h("select", {}, h("option", { value: "" }, "بدون ثبت پیشرفت"),
        Object.entries(PROGRESS).map(([value, label]) => h("option", { value }, label)));
      choice.value = feedback.progress ?? "";
      const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیشرفت");
      const form = h("form", { class: "stack" }, field("پیشرفت خصوصی من", choice),
        h("div", {}, save));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        busy(save, async () => {
          await api("PUT", `${path}/progress`, { revision: feedback.revision, progress: choice.value || null });
          if (panel.isConnected) await load();
        });
      });
      panel.replaceChildren(current, feedback.revision && form);
      return;
    }
    const next = h("select", { required: true },
      h("option", { value: "" }, "انتخاب گام آموزشی"),
      Object.entries(NEXT_STEPS).map(([value, label]) => h("option", { value }, label)));
    next.value = feedback.next_step ?? "";
    const material = h("select", {}, h("option", { value: "" }, "بدون منبع"),
      h("optgroup", { label: "مطالعهٔ پژوهش" }, materialOptions(READING_TITLES)),
      h("optgroup", { label: "پروندهٔ آموزشی ساختگی" }, materialOptions(STUDY_CASE_TITLES)));
    material.value = feedback.material ?? "";
    const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت برای دانشجو");
    const remove = h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
      const button = event.currentTarget;
      if (!await confirmAction("پس گرفتن بازخورد", "بازخورد از پروندهٔ آموزشی دانشجو برداشته می‌شود.", "پس گرفتن")
        || !button.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", path);
        if (panel.isConnected) await load();
      });
    } }, "پس گرفتن بازخورد");
    const form = h("form", { class: "stack" }, field("گام بعدی آموزشی", next), field("منبع آموزشی", material),
      h("div", { class: "row" }, save, feedback.next_step && remove));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        await api("PUT", path, { next_step: next.value, material: material.value || null });
        if (panel.isConnected) await load();
      });
    });
    panel.replaceChildren(current, form);
  }
  await load();
}
