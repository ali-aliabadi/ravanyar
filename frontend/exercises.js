import { api, busy, chip, confirmAction, faDay, faTime, field, h } from "./lib.js";
import { calendarReminder } from "./calendar-reminder-download.js";
import { resourceLabels, resourceLink, resourceProvenance } from "./explore.js";
import { dayLabel, deadlineOptions, MAX_DAILY_OCCURRENCES } from "./planner-dates.js";

const MINE = "/me/exercises";
const ASSIGNED = "/therapist/exercises";
const PAGE_SIZE = 20; // matches the server paginator
const TEMPLATES = {
  review_resource: {
    label: "مرور یک منبع آموزشی",
    text: "منبع پیوست را مرور کنید و نکته‌ها یا پرسش‌هایی را که دوست دارید در جلسه مطرح کنید، یادداشت کنید.",
  },
  agreed_practice: {
    label: "مرور تمرین توافق‌شده",
    text: "تمرینی را که در جلسه با هم مشخص کردیم انجام دهید. اگر مایل بودید، یادداشت کوتاهی برای گفت‌وگو در جلسهٔ بعد آماده کنید.",
  },
  next_session: {
    label: "آمادگی برای جلسهٔ بعد",
    text: "موضوع‌ها یا پرسش‌هایی را که دوست دارید در جلسهٔ بعد دربارهٔ آن‌ها صحبت کنیم، یادداشت کنید.",
  },
};
const sessionLabel = (date) => `${faDay(date)}، ساعت ${faTime(date)}`;

async function renderExercises(view, { me }) {
  const therapist = me.role === "therapist";
  const [, route, entryId] = location.hash.split("/");
  const booking = therapist && route;
  const detail = !therapist && route === "item" && entryId;
  const panel = h("section", { class: "card stack" });
  const list = h("div", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, detail ? "تمرین بین جلسات" : "تمرین‌های بین جلسات"),
    detail && h("div", { class: "row" },
      h("a", { class: "btn ghost small", href: "#record/timeline" }, "بازگشت به رویدادهای پرونده"),
      h("a", { class: "btn ghost small", href: "#exercises" }, "همهٔ تمرین‌ها")),
    booking && h("a", { class: "btn ghost small", href: "#exercises" }, "همهٔ جلسات اخیر")), panel);
  let path = MINE;
  let latestRequest = 0;

  function withdrawControl(endpoint, label, explanation, page) {
    const button = h("button", { class: "btn ghost small", type: "button" }, label);
    button.addEventListener("click", () => busy(button, async () => {
      if (!await confirmAction(label, explanation, label) || !button.isConnected) return;
      await api("DELETE", endpoint);
      if (button.isConnected) await loadPage(page);
    }));
    return button;
  }

  async function fetchPage(page) {
    if (!detail) return await api("GET", `${path}?page=${page}`);
    try {
      const item = await api("GET", `${MINE}/${encodeURIComponent(detail)}`);
      return { items: [item], count: 1 };
    } catch (err) {
      if (err.status !== 404 && err.status !== 422) throw err;
      return { items: [], count: 0 };
    }
  }

  async function loadPage(page) {
    const request = ++latestRequest;
    const { items, count } = await fetchPage(page);
    if (request !== latestRequest || !panel.isConnected) return;
    const seenSeries = new Set();
    const entries = items.map((item) => {
      const toggle = therapist ? null : h("button", { class: "btn ghost small", type: "button" },
        item.complete ? "بازگرداندن به انجام‌نشده" : "انجام شد");
      toggle?.addEventListener("click", () => busy(toggle, async () => {
        await api("PUT", `${MINE}/${encodeURIComponent(item.id)}`, { complete: !item.complete });
        if (panel.isConnected) await loadPage(page);
      }));
      const withdraw = therapist && !item.complete && withdrawControl(
        `${path}/${encodeURIComponent(item.id)}`, "پس گرفتن تمرین",
        "این نوبت از تمرین‌های مراجع و برنامه‌ریز حذف می‌شود. فایل‌های تقویم دانلودشده به همان شکل می‌مانند.",
        items.length === 1 ? Math.max(1, page - 1) : page);
      const canStop = therapist && item.series_id && !item.complete && !item.overdue && !seenSeries.has(item.series_id);
      const stop = canStop && withdrawControl(
        `${path}/series/${encodeURIComponent(item.series_id)}`, "توقف تکرار تمرین",
        "نوبت‌های انجام‌نشدهٔ این تمرین از امروز به بعد حذف می‌شوند. نوبت‌های قبلی، نوبت‌های تکمیل‌شده و فایل‌های تقویم دانلودشده به همان شکل می‌مانند.",
        1);
      if (canStop) seenSeries.add(item.series_id);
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
        (toggle || withdraw || stop) && h("div", { class: "row" }, toggle, withdraw, stop),
        !therapist && item.due_on && !item.complete && !item.overdue
          && calendarReminder(`${MINE}/${encodeURIComponent(item.id)}`, { filename: "exercise-reminder.ics" })));
    });
    const nav = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => loadPage(target)) }, label);
    const links = [page > 1 && nav(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && nav(page + 1, "صفحهٔ بعد")].filter(Boolean);
    list.replaceChildren(entries.length ? h("ul", { class: "docs" }, entries)
      : h("p", { class: "muted" }, detail ? "این تمرین در دسترس نیست." : "هنوز تمرینی ثبت نشده است."));
    if (links.length) list.append(h("div", { class: "row" }, links));
  }

  if (!therapist) {
    panel.append(list);
    await loadPage(1);
    return;
  }

  const query = booking ? `?booking_id=${encodeURIComponent(booking)}` : "";
  const sessions = await api("GET", `${ASSIGNED}/sessions${query}`);
  if (!panel.isConnected) return;
  if (!sessions.length) {
    panel.append(h("p", { class: "muted" }, "هنوز جلسهٔ پایان‌یافته‌ای برای تعریف تمرین ندارید."));
    return;
  }
  const catalog = await api("GET", "/resources");
  if (!panel.isConnected) return;
  const select = h("select", { disabled: Boolean(booking) }, sessions.map((session) =>
    h("option", { value: session.booking_id }, sessionLabel(session.start_at))));
  const text = h("textarea", { rows: 4, dir: "auto", required: true, maxlength: 2000 });
  const template = h("select", { name: "exercise_template" }, h("option", { value: "" }, "انتخاب قالب"),
    Object.entries(TEMPLATES).map(([value, preset]) => h("option", { value }, preset.label)));
  const apply = h("button", { class: "btn ghost small", type: "button", "data-action": "apply-template",
    disabled: true }, "افزودن متن قالب");
  function updateTemplate() {
    apply.disabled = !template.value || Boolean(text.value.trim());
  }
  template.addEventListener("change", updateTemplate);
  text.addEventListener("input", updateTemplate);
  apply.addEventListener("click", () => {
    const preset = TEMPLATES[template.value];
    if (!preset || text.value.trim()) return;
    text.value = preset.text;
    template.value = "";
    updateTemplate();
    text.focus();
  });
  const resource = h("select", { name: "resource_id" }, h("option", { value: "" }, "بدون منبع پیوست"),
    catalog.map((item) => h("option", { value: item.id }, item.title)));
  const preview = h("section", { class: "note stack", hidden: true,
    "aria-label": "پیش‌نمایش منبع آموزشی", "aria-live": "polite" });
  function updateResource() {
    const item = catalog.find(({ id }) => id === resource.value);
    text.required = !item;
    preview.hidden = !item;
    preview.replaceChildren(...(item ? [h("p", { class: "muted" }, `${item.publisher}، ${resourceLabels(item)}`),
      ...resourceProvenance(item), h("p", {}, item.description),
      h("div", {}, resourceLink(item, "باز کردن منبع"))] : []));
  }
  const due = h("select", { name: "due_on" });
  const repeat = h("select", { name: "repeat" },
    h("option", { value: "once" }, "یک‌بار"),
    h("option", { value: "daily" }, "روزانه"),
    h("option", { value: "weekly" }, "هفتگی"));
  const count = h("input", { name: "occurrences", type: "number", min: 2, step: 1, required: true });
  const countField = field("تعداد دفعات", count);
  const occurrenceCount = () => repeat.value === "once" ? 1 : Number(count.value);
  function deadlineChoices(day) {
    const recurring = repeat.value !== "once";
    const interval = repeat.value === "weekly" ? 7 : 1;
    const limit = 1 + Math.floor((MAX_DAILY_OCCURRENCES - 1) / interval);
    count.max = String(limit);
    count.disabled = countField.hidden = !recurring;
    due.required = recurring;
    const occurrences = recurring ? Math.max(2, Math.min(limit, Math.floor(occurrenceCount()) || 2)) : 1;
    const span = (occurrences - 1) * interval;
    deadlineOptions(due, day, span);
  }
  repeat.addEventListener("change", () => {
    count.value = repeat.value === "once" ? "" : "2";
    deadlineChoices(due.value);
  });
  count.addEventListener("input", () => deadlineChoices(due.value));
  deadlineChoices("");
  resource.addEventListener("change", updateResource);
  const send = h("button", { class: "btn primary", type: "submit" }, "ارسال تمرین به مراجع");
  const form = h("form", { class: "stack" },
    h("div", { class: "row" }, field("قالب اختیاری تمرین", template), apply), field("متن تمرین", text),
    field("منبع آموزشی", resource), preview, field("تکرار تمرین", repeat), field("نخستین مهلت انجام (تهران)", due),
    countField, h("div", {}, send));
  const choose = () => { path = `${ASSIGNED}/${encodeURIComponent(select.value)}`; };
  select.addEventListener("change", () => {
    choose();
    text.value = "";
    template.value = "";
    updateTemplate();
    resource.value = "";
    repeat.value = "once";
    deadlineChoices("");
    updateResource();
    list.replaceChildren();
    busy(select, () => loadPage(1));
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const value = text.value.trim();
    const resourceId = resource.value;
    const deadline = due.value;
    const cadence = repeat.value;
    const occurrences = occurrenceCount();
    if (!value && !resourceId) return;
    const target = path;
    busy(send, async () => {
      await api("POST", target, { text: value, resource_id: resourceId || null,
        due_on: deadline || null, repeat_days: cadence === "daily" ? occurrences : 1,
        repeat_weeks: cadence === "weekly" ? occurrences : 1 });
      if (path !== target || !panel.isConnected) return;
      if (text.value.trim() === value) text.value = "";
      updateTemplate();
      if (resource.value === resourceId) resource.value = "";
      if (due.value === deadline && repeat.value === cadence && occurrenceCount() === occurrences) {
        repeat.value = "once";
        deadlineChoices("");
      }
      updateResource();
      await loadPage(1);
    });
  });
  panel.append(field("جلسهٔ پایان‌یافته", select), form, list);
  choose();
  await loadPage(1);
}

export const exercisesTab = { id: "exercises", label: "تمرین‌ها", render: renderExercises };
