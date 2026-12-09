import { api, busy, chip, faDay, faTime, field, h } from "./lib.js";
import { calendarReminder } from "./calendar-reminder-download.js";
import { resourceLink } from "./explore.js";
import { dayLabel, deadlineOptions, MAX_DAILY_OCCURRENCES } from "./planner-dates.js";

const MINE = "/me/exercises";
const ASSIGNED = "/therapist/exercises";
const PAGE_SIZE = 20; // matches the server paginator
const sessionLabel = (date) => `${faDay(date)}، ساعت ${faTime(date)}`;

async function renderExercises(view, { me }) {
  const therapist = me.role === "therapist";
  const panel = h("section", { class: "card stack" });
  const list = h("div", { class: "stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "تمرین‌های بین جلسات")), panel);
  let path = MINE;
  let latestRequest = 0;

  async function loadPage(page) {
    const request = ++latestRequest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (request !== latestRequest || !panel.isConnected) return;
    const entries = items.map((item) => {
      const toggle = therapist ? null : h("button", { class: "btn ghost small", type: "button" },
        item.complete ? "بازگرداندن به انجام‌نشده" : "انجام شد");
      toggle?.addEventListener("click", () => busy(toggle, async () => {
        await api("PUT", `${MINE}/${encodeURIComponent(item.id)}`, { complete: !item.complete });
        if (panel.isConnected) await loadPage(page);
      }));
      return h("li", {}, h("div", { class: "note stack" },
        h("div", { class: "row" }, h("small", { class: "muted" }, sessionLabel(item.session_at)),
          item.complete ? chip("انجام‌شده", "ok") : item.overdue
            ? chip("مهلت گذشته", "warn") : chip("در انتظار انجام")),
        item.due_on && h("div", {},
          h("time", { datetime: item.due_on }, `مهلت انجام: ${dayLabel(item.due_on)}`)),
        item.text && h("p", { class: "exercise-text", dir: "auto" }, item.text),
        !item.text && !item.resource && h("p", { class: "muted" }, "منبع تمرین در دسترس نیست."),
        item.resource && h("div", {},
          resourceLink(item.resource, item.resource.title),
          h("small", { class: "muted" }, ` ${item.resource.publisher}، ${item.resource.language}`)),
        toggle && h("div", {}, toggle),
        !therapist && item.due_on && !item.complete && !item.overdue
          && calendarReminder(`${MINE}/${encodeURIComponent(item.id)}`, { filename: "exercise-reminder.ics" })));
    });
    const nav = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => loadPage(target)) }, label);
    const links = [page > 1 && nav(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && nav(page + 1, "صفحهٔ بعد")].filter(Boolean);
    list.replaceChildren(entries.length ? h("ul", { class: "docs" }, entries)
      : h("p", { class: "muted" }, "هنوز تمرینی ثبت نشده است."));
    if (links.length) list.append(h("div", { class: "row" }, links));
  }

  if (!therapist) {
    panel.append(list);
    await loadPage(1);
    return;
  }

  const sessions = await api("GET", `${ASSIGNED}/sessions`);
  if (!panel.isConnected) return;
  if (!sessions.length) {
    panel.append(h("p", { class: "muted" }, "هنوز جلسهٔ پایان‌یافته‌ای برای تعریف تمرین ندارید."));
    return;
  }
  const catalog = await api("GET", "/resources");
  if (!panel.isConnected) return;
  const select = h("select", {}, sessions.map((session) =>
    h("option", { value: session.booking_id }, sessionLabel(session.start_at))));
  const text = h("textarea", { rows: 4, dir: "auto", required: true, maxlength: 2000 });
  const resource = h("select", {}, h("option", { value: "" }, "بدون منبع پیوست"),
    catalog.map((item) => h("option", { value: item.id }, item.title)));
  const due = h("select", { name: "due_on" });
  const repeat = h("input", { type: "checkbox" });
  const days = h("input", { type: "number", min: 2, max: MAX_DAILY_OCCURRENCES, step: 1, required: true });
  const countField = field("تعداد روزها", days);
  function deadlineChoices(day) {
    days.disabled = countField.hidden = !repeat.checked;
    due.required = repeat.checked;
    const span = repeat.checked ? Math.max(2, Math.min(MAX_DAILY_OCCURRENCES, Number(days.value) || 2)) - 1 : 0;
    deadlineOptions(due, day, span);
  }
  repeat.addEventListener("change", () => {
    days.value = repeat.checked ? "2" : "";
    deadlineChoices(due.value);
  });
  days.addEventListener("change", () => deadlineChoices(due.value));
  deadlineChoices("");
  resource.addEventListener("change", () => { text.required = !resource.value; });
  const send = h("button", { class: "btn primary", type: "submit" }, "ارسال تمرین به مراجع");
  const form = h("form", { class: "stack" }, field("متن تمرین", text),
    field("منبع آموزشی", resource), field("روز پایان مهلت (تهران)", due),
    h("div", { class: "checks" }, h("label", {}, repeat, "تکرار روزانه از مهلت انتخاب‌شده")),
    countField, h("div", {}, send));
  const choose = () => { path = `${ASSIGNED}/${encodeURIComponent(select.value)}`; };
  select.addEventListener("change", () => {
    choose();
    text.value = "";
    resource.value = "";
    repeat.checked = false;
    deadlineChoices("");
    text.required = true;
    list.replaceChildren();
    busy(select, () => loadPage(1));
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const value = text.value.trim();
    const resourceId = resource.value;
    const deadline = due.value;
    const occurrences = repeat.checked ? Number(days.value) : 1;
    if (!value && !resourceId) return;
    const target = path;
    busy(send, async () => {
      await api("POST", target, { text: value, resource_id: resourceId || null,
        due_on: deadline || null, repeat_days: occurrences });
      if (path !== target || !panel.isConnected) return;
      if (text.value.trim() === value) text.value = "";
      if (resource.value === resourceId) resource.value = "";
      if (due.value === deadline && (repeat.checked ? Number(days.value) : 1) === occurrences) {
        repeat.checked = false;
        deadlineChoices("");
      }
      text.required = !resource.value;
      await loadPage(1);
    });
  });
  panel.append(field("جلسهٔ پایان‌یافته", select), form, list);
  choose();
  await loadPage(1);
}

export const exercisesTab = { id: "exercises", label: "تمرین‌ها", render: renderExercises };
