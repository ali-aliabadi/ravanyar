import { api, busy, chip, field, h, toast } from "./lib.js";

const SETTINGS = "/therapist/mentoring";
const PAGE_SIZE = 20;
export const MENTORING_TOPICS = { case_study: "مطالعهٔ موردی", research_methods: "روش پژوهش", study_skills: "مهارت‌های مطالعه" };

function requestForm(mentor) {
  const topic = h("select", { required: true }, mentor.mentor_topics.map((value) =>
    h("option", { value }, MENTORING_TOPICS[value])));
  const send = h("button", { class: "btn primary small", type: "submit" }, "ارسال درخواست");
  const form = h("form", { class: "stack" }, field("موضوع جلسهٔ آموزشی", topic), h("div", {}, send));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(send, async () => {
      await api("POST", "/me/mentoring-requests", { mentor_id: mentor.id, topic: topic.value });
      if (form.isConnected) form.replaceWith(h("a", { class: "link", href: "#guide/mentoring-requests" }, "درخواست ارسال شد. پیگیری درخواست"));
    });
  });
  return h("details", {}, h("summary", {}, "درخواست جلسهٔ آموزشی"), form);
}

export async function renderAcademicMentors(view, role) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const topic = h("select", {}, h("option", { value: "" }, "همهٔ موضوع‌ها"),
    Object.entries(MENTORING_TOPICS).map(([value, name]) => h("option", { value }, name)));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "راهنمایان آموزشی"),
    h("div", { class: "row" },
      h("a", { class: "btn ghost small", href: "#guide/research" }, "بازگشت به مطالعهٔ پژوهش‌ها"),
      h("a", { class: "btn ghost small", href: "#guide/mentoring-requests" }, "درخواست‌های آموزشی"))),
    h("div", { class: "card" }, field("موضوع راهنمایی آموزشی", topic)), list);
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const query = new URLSearchParams({ page: String(page) });
    if (topic.value) query.set("topic", topic.value);
    const { items, count } = await api("GET", `/academic-mentors?${query}`);
    if (request !== latest || !list.isConnected) return;
    const rows = items.map((item) => h("article", { class: "card stack" },
      h("h2", { dir: "auto" }, item.display_name), h("p", { dir: "auto" }, item.title),
      h("div", { class: "row" }, item.mentor_topics.map((value) => chip(MENTORING_TOPICS[value]))),
      role === "client" && requestForm(item)));
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(rows.length ? h("div", { class: "directory-grid" }, rows)
      : h("p", { class: "muted" }, "هنوز راهنمایی برای این موضوع ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  topic.addEventListener("change", () => busy(topic, () => load()));
  await load();
}

export function mentoringSettings(approved) {
  const summary = h("summary", {}, "معرفی در فهرست راهنمایان آموزشی");
  const body = h("div", { class: "stack" });
  const panel = h("details", { class: "card" }, summary, body);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    body.replaceChildren();
    if (!panel.open) return;
    busy(summary, async () => {
      const { topics } = await api("GET", SETTINGS);
      if (request !== latest || !panel.open || !panel.isConnected) return;
      if (!approved) {
        body.append(h("p", { class: "muted" }, "معرفی پس از تأیید پروفایل حرفه‌ای در دسترس است."));
        if (topics.length) {
          const clear = h("button", { type: "button", class: "btn ghost small", onclick: () => busy(clear, async () => {
            await api("PUT", SETTINGS, { topics: [] });
            if (clear.isConnected) clear.remove();
          }) }, "برداشتن معرفی");
          body.append(h("div", {}, clear));
        }
        return;
      }
      const fields = Object.entries(MENTORING_TOPICS).map(([value, label]) => {
        const input = h("input", { type: "checkbox", value, checked: topics.includes(value) });
        return { input, label: h("label", {}, input, label) };
      });
      const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ موضوع‌ها");
      const form = h("form", { class: "stack" }, h("p", { class: "muted" },
        "موضوع‌های انتخابی همراه نام نمایشی و عنوان حرفه‌ای شما در فهرست راهنمایان دیده می‌شوند. برای خروج از فهرست، همهٔ گزینه‌ها را خاموش کنید و ذخیره بزنید."),
      h("fieldset", { class: "checks" }, h("legend", {}, "موضوع‌های راهنمایی"), fields.map((entry) => entry.label)),
      h("div", {}, save));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const selected = fields.filter(({ input }) => input.checked).map(({ input }) => input.value);
        busy(save, async () => {
          await api("PUT", SETTINGS, { topics: selected });
          if (form.isConnected) toast(selected.length ? "موضوع‌ها ذخیره شدند." : "معرفی برداشته شد.", true);
        });
      });
      body.append(form);
    });
  });
  return panel;
}
