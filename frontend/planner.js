import { api, busy, chip, confirmAction, fa, faDay, faTime, field, h, tehranDay, toast } from "./lib.js";
import { calendarReminder, calendarReminderDownload } from "./calendar-reminder-download.js";
import { currentWeek, dayLabel, deadlineOptions, MAX_DAILY_OCCURRENCES, shiftDay } from "./planner-dates.js";
import { plannerReminderControl } from "./planner-reminder.js";
import { plannerSubscriptionControl } from "./planner-subscription.js";
import { WORKSHOP_STAGE_LABELS } from "./workshop-agenda.js";
import { SHOW_POST_MVP } from "./mvp.js";

const PATH = "/me/planner/tasks";
const PAGE_SIZE = 20;
const EXERCISE_SECTIONS = {
  today: { title: "تمرین‌های امروز", empty: "تمرینی با مهلت امروز ندارید." },
  overdue: { title: "تمرین‌های عقب‌افتاده", empty: "تمرین انجام‌نشده‌ای از ۷ روز گذشته باقی نمانده است." },
};
const STUDY_TEMPLATES = {
  read: { title: "خواندن یک بخش از منبع آموزشی", cadence: "daily", count: 3 },
  questions: { title: "آماده‌کردن پرسش‌ها برای جلسهٔ آموزشی", cadence: "once", count: "" },
  review: { title: "مرور یادداشت‌های مطالعه", cadence: "weekly", count: 4 },
};

function seriesProgress(seriesId) {
  const output = h("span", { class: "muted", role: "status" });
  const show = h("button", { class: "btn ghost small", type: "button" }, "پیشرفت برنامهٔ تکراری");
  show.addEventListener("click", () => busy(show, async () => {
    const { completed, total } = await api("GET", `/me/planner/series/${encodeURIComponent(seriesId)}/progress`);
    if (output.isConnected) output.textContent = `${fa(completed)} از ${fa(total)} کار انجام شده`;
  }));
  return h("div", { class: "row" }, show, output);
}

function seriesEditor(item, reload) {
  const title = h("input", { type: "text", dir: "auto", required: true, maxlength: 200, value: item.title });
  const high = h("input", { type: "checkbox", checked: item.priority === "high" });
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ تغییر برنامه");
  const form = h("form", { class: "stack" }, field("نام کار", title),
    h("div", { class: "checks" }, h("label", {}, high, "اولویت بالا")),
    h("p", { class: "muted" }, "تغییرات برای کارهای انجام‌نشدهٔ این برنامه از امروز به بعد اعمال می‌شوند."),
    h("div", {}, save));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(save, async () => {
      await api("PUT", `/me/planner/series/${encodeURIComponent(item.series_id)}`, {
        title: title.value.trim(), priority: high.checked ? "high" : "normal",
      });
      if (!form.isConnected) return;
      toast("برنامهٔ تکراری به‌روز شد.", true);
      await reload();
    });
  });
  return h("details", {}, h("summary", {}, "ویرایش برنامهٔ تکراری"), form);
}

function timedAgendaRow(start_at, path, label) {
  return {
    day: tehranDay(start_at),
    instant: Date.parse(start_at),
    node: h("li", {}, h("a", { href: path }, label), " · ",
      h("time", { datetime: start_at }, `${faDay(start_at)}، ${faTime(start_at)}`)),
  };
}

function agendaList(week, agenda) {
  const { appointments, exercises, goal_reviews = [] } = agenda;
  const { academic_sessions = [], workshops = [], workshop_stages = [] } = SHOW_POST_MVP ? agenda : {};
  const rows = [
    ...appointments.map(({ start_at }) => timedAgendaRow(start_at, "#bookings", "جلسه")),
    ...academic_sessions.map(({ start_at }) => timedAgendaRow(start_at, "#guide/mentoring-requests", "جلسهٔ آموزشی")),
    ...workshops.map(({ start_at }) => timedAgendaRow(start_at, "#workshops/registrations", "کارگاه")),
    ...workshop_stages.map(({ start_at, kind }) =>
      timedAgendaRow(start_at, "#workshops/registrations", WORKSHOP_STAGE_LABELS[kind])),
  ].sort((first, second) => first.instant - second.instant);
  rows.push(...exercises.map((item) => ({
    day: item.due_on,
    node: h("li", {}, h("a", { href: "#exercises", dir: "auto" }, item.label || "تمرین"), " · ",
      h("time", { datetime: item.due_on }, dayLabel(item.due_on)),
      item.complete && chip("انجام‌شده", "ok")),
  })));
  rows.push(...goal_reviews.map((day) => ({
    day,
    node: h("li", {}, h("a", { href: "#record" }, "بازبینی هدف درمان"), " · ",
      h("time", { datetime: day }, dayLabel(day))),
  })));
  rows.sort((first, second) => first.day.localeCompare(second.day));
  const now = Date.now();
  const learningDue = [...academic_sessions, ...workshops, ...workshop_stages]
    .some(({ start_at }) => Date.parse(start_at) > now);
  return h("section", { class: "stack" }, h("h2", {}, "رویدادها و یادآوری‌های این هفته"),
    rows.length ? h("ul", { class: "docs" }, rows.map(({ node }) => node))
      : h("p", { class: "muted" }, "رویدادی برای این هفته ثبت نشده است."),
    learningDue && h("details", { class: "card" }, h("summary", {}, "فایل تقویم رویدادهای آموزشی"),
      h("p", { class: "muted" }, "فایل فقط زمان‌های آموزشی پیش رو را با عنوان عمومی دارد. می‌توانید آن را به تقویم خود وارد کنید."),
      calendarReminderDownload(`/me/planner/agenda/${encodeURIComponent(week)}/learning-calendar`,
        "learning-week.ics", "در زمان رویداد")));
}

function assignedExerciseList(items, { title, empty }, reload) {
  const rows = items.map((item) => {
    const done = h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, async () => {
        await api("PUT", `/me/exercises/${encodeURIComponent(item.id)}`, { complete: !item.complete });
        await reload();
      }),
    }, item.complete ? "بازگرداندن به انجام‌نشده" : "انجام شد");
    return h("li", {}, h("div", { class: "stack" }, h("strong", { dir: "auto" }, item.label),
      item.complete && chip("انجام‌شده", "ok"),
      h("time", { datetime: item.due_on }, dayLabel(item.due_on)), h("div", {}, done)));
  });
  return h("section", { class: "stack", "aria-label": title },
    h("h2", {}, title), rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, empty));
}

async function renderPlanner(view) {
  const listing = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("section", { class: "card stack" });
  const toolbar = h("div", { class: "row" });
  const title = h("input", { type: "text", name: "title", maxlength: 200, required: true, dir: "auto" });
  const due = h("select", { name: "due_on" });
  const high = h("input", { type: "checkbox", name: "high" });
  const repeat = h("select", { name: "cadence" }, h("option", { value: "once" }, "یک بار"),
    h("option", { value: "daily" }, "هر روز"), h("option", { value: "weekly" }, "هر هفته"));
  const count = h("input", { name: "occurrences", type: "number", min: 2, step: 1, required: true });
  const countField = field("تعداد نوبت‌ها با احتساب اولین روز", count);
  const repetition = h("div", { class: "stack" }, field("تکرار", repeat), countField);
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ کار");
  const cancel = h("button", { class: "btn ghost small", type: "button" }, "انصراف");
  const template = h("select", { name: "template" }, h("option", { value: "" }, "انتخاب قالب"),
    Object.entries(STUDY_TEMPLATES).map(([id, item]) => h("option", { value: id }, item.title)));
  const apply = h("button", { class: "btn ghost small", type: "button", disabled: true }, "پرکردن فرم با قالب");
  const templates = h("div", { class: "row" }, field("قالب آموزشی", template), apply);
  const summary = h("summary", {}, "افزودن کار شخصی");
  const form = h("form", { class: "stack planner-form" },
    SHOW_POST_MVP && templates, field("عنوان کار", title), field("روز پایان مهلت (تهران)", due), repetition,
    h("div", { class: "checks" }, h("label", {}, high, "اولویت بالا")),
    h("div", { class: "row" }, save, cancel));
  const editor = h("details", { class: "card" }, summary, form);
  panel.append(toolbar, listing, plannerReminderControl(), plannerSubscriptionControl());
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "برنامه‌ریز شخصی")),
    editor, panel);

  let editing = null;
  const today = location.hash === "#planner/today";
  const overdue = location.hash === "#planner/overdue";
  const exerciseScope = today ? "today" : overdue ? "overdue" : "";
  let week = location.hash === "#planner/week" ? currentWeek() : "";
  let page = 1;
  let latest = 0;

  function updateDates(selected) {
    const recurring = repeat.value !== "once";
    const daily = repeat.value === "daily";
    const max = daily ? MAX_DAILY_OCCURRENCES : 8;
    count.max = max;
    count.disabled = countField.hidden = !recurring;
    due.required = recurring;
    const occurrences = Math.max(2, Math.min(max, Number(count.value) || 2));
    deadlineOptions(due, selected, recurring ? (occurrences - 1) * (daily ? 1 : 7) : 0);
  }

  function setEditor(item) {
    editing = item?.id ?? null;
    title.value = item?.title ?? "";
    high.checked = item?.priority === "high";
    repeat.value = "once";
    count.value = "";
    repetition.hidden = Boolean(item);
    templates.hidden = Boolean(item);
    template.value = "";
    apply.disabled = true;
    updateDates(item ? item.due_on ?? "" : today ? tehranDay(Date.now()) : "");
    summary.textContent = item ? "ویرایش کار شخصی" : "افزودن کار شخصی";
    editor.hidden = overdue && !item;
    editor.open = Boolean(item);
    if (item) title.focus();
  }
  setEditor(null);
  if (location.hash === "#planner/new/study") {
    title.value = "مرور منبع آموزشی";
    editor.open = true;
    title.focus();
  }
  template.addEventListener("change", () => { apply.disabled = !template.value; });
  apply.addEventListener("click", () => {
    const preset = STUDY_TEMPLATES[template.value];
    if (editing || !preset) return;
    title.value = preset.title;
    repeat.value = preset.cadence;
    count.value = preset.count;
    updateDates(due.value);
    title.focus();
  });
  repeat.addEventListener("change", () => {
    count.value = repeat.value === "daily" ? "7" : "2";
    updateDates(due.value);
  });
  count.addEventListener("change", () => updateDates(due.value));
  cancel.addEventListener("click", () => {
    setEditor(null);
    (editor.hidden ? toolbar.querySelector('[aria-current="page"]') : summary)?.focus();
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = title.value.trim();
    if (!text) return;
    const id = editing;
    const payload = { title: text, priority: high.checked ? "high" : "normal", due_on: due.value || null };
    if (!id && repeat.value === "weekly") payload.weeks = Number(count.value);
    if (!id && repeat.value === "daily") payload.days = Number(count.value);
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${PATH}/${encodeURIComponent(id)}` : PATH, payload);
      if (!panel.isConnected) return;
      if (id === editing) setEditor(null);
      await load(1);
    });
  });

  function changeWeek(next, event) {
    week = next;
    zoneControls();
    listing.replaceChildren();
    return busy(event.currentTarget, () => load(1));
  }

  function zoneControls() {
    const mode = (label, path, active) => h("a", {
      href: path, class: active ? "btn primary small" : "btn ghost small",
      "aria-current": active ? "page" : null,
    }, label);
    toolbar.replaceChildren(mode("همهٔ کارها", "#planner", !week && !today && !overdue),
      mode("کارهای امروز", "#planner/today", today),
      mode("سررسید گذشته", "#planner/overdue", overdue),
      mode("تقویم هفتگی", "#planner/week", Boolean(week)));
    if (overdue) toolbar.append(h("small", { class: "muted" }, "کارهای انجام‌نشدهٔ ۷ روز گذشته به وقت تهران"));
    if (week) {
      const step = (days, label) => h("button", { type: "button", class: "btn ghost small",
        onclick: (event) => changeWeek(shiftDay(week, days), event) }, label);
      toolbar.append(h("b", {}, `${dayLabel(week)} تا ${dayLabel(shiftDay(week, 6))}`),
        step(-7, "هفتهٔ قبل"), step(7, "هفتهٔ بعد"));
      if (week !== currentWeek()) toolbar.append(h("button", { type: "button", class: "btn ghost small",
        onclick: (event) => changeWeek(currentWeek(), event) }, "هفتهٔ جاری"));
    }
  }

  function taskRow(item, showSeries) {
    const path = `${PATH}/${encodeURIComponent(item.id)}`;
    const status = h("button", { class: "btn ghost small", type: "button" },
      item.complete ? "بازگرداندن به انجام‌نشده" : "انجام شد");
    status.addEventListener("click", () => busy(status, async () => {
      await api("PUT", `${path}/completion`, { complete: !item.complete });
      if (panel.isConnected) await load(page);
    }));
    const edit = h("button", { class: "btn ghost small", type: "button", onclick: () => setEditor(item) }, "ویرایش");
    const remove = h("button", { class: "btn danger small", type: "button" }, "حذف");
    remove.addEventListener("click", async () => {
      if (!await confirmAction("حذف کار شخصی", "این کار برای همیشه از برنامه‌ریز حذف می‌شود.", "حذف کار")) return;
      if (!panel.isConnected) return;
      await busy(remove, async () => {
        await api("DELETE", path);
        if (!panel.isConnected) return;
        if (editing === item.id) setEditor(null);
        await load(page);
      });
    });
    const stop = item.series_id && !item.complete && item.due_on >= tehranDay(Date.now())
      && h("button", { class: "btn ghost small", type: "button" }, "توقف تکرار");
    if (stop) stop.addEventListener("click", async () => {
      const ok = await confirmAction("توقف تکرار",
        "کارهای انجام‌نشدهٔ این برنامه از امروز به بعد حذف می‌شوند.", "توقف تکرار");
      if (!ok || !panel.isConnected) return;
      await busy(stop, async () => {
        await api("DELETE", `/me/planner/series/${encodeURIComponent(item.series_id)}`);
        if (!panel.isConnected) return;
        setEditor(null);
        await load(page);
      });
    });
    return h("li", {}, h("div", { class: "note stack" },
      h("div", { class: "row" }, h("strong", { dir: "auto" }, item.title),
        item.priority === "high" && chip("اولویت بالا", "warn"),
        item.series_id && chip(item.cadence === "daily" ? "روزانه" : "هفتگی"),
        item.complete && chip("انجام‌شده", "ok")),
      item.due_on && h("time", { datetime: item.due_on }, dayLabel(item.due_on)),
      h("div", { class: "row" }, status, edit, remove, stop),
      showSeries && seriesProgress(item.series_id),
      showSeries && seriesEditor(item, () => load(page)),
      showSeries && calendarReminder(`/me/planner/series/${encodeURIComponent(item.series_id)}`, {
        title: "یادآورهای برنامهٔ تکراری", filename: "plan-reminders.ics",
      }),
      !item.complete && item.due_on && item.due_on >= tehranDay(Date.now()) && calendarReminder(path)));
  }

  async function load(number) {
    const request = ++latest;
    const query = new URLSearchParams({ page: String(number) });
    if (today) query.set("day", tehranDay(Date.now()));
    if (week) query.set("week", week);
    const [{ items, count }, agenda, assigned] = await Promise.all([
      api("GET", `${overdue ? `${PATH}/overdue` : PATH}?${query}`),
      week ? api("GET", `/me/planner/agenda?week=${encodeURIComponent(week)}`) : null,
      exerciseScope ? api("GET", `/me/planner/exercises/${exerciseScope}`) : null,
    ]);
    if (request !== latest || !panel.isConnected) return;
    if (number > 1 && (number - 1) * PAGE_SIZE >= count) return load(number - 1);
    page = number;
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    const seenSeries = new Set();
    const rows = items.map((item) => {
      const firstOccurrence = item.series_id && !seenSeries.has(item.series_id);
      if (firstOccurrence) seenSeries.add(item.series_id);
      return taskRow(item, firstOccurrence);
    });
    listing.replaceChildren(...(agenda ? [agendaList(week, agenda)] : []),
      exerciseScope && h("h2", {}, today ? "کارهای شخصی امروز" : "کارهای شخصی عقب‌افتاده"),
      rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, overdue ? "کار انجام‌نشده‌ای از ۷ روز گذشته باقی نمانده است."
        : today ? "کاری با مهلت امروز ثبت نشده است."
        : week ? "کاری برای این هفته ثبت نشده است." : "هنوز کاری ثبت نکرده‌اید."),
    h("div", { class: "row" }, number > 1 && go(number - 1, "صفحهٔ قبل"),
      number * PAGE_SIZE < count && go(number + 1, "صفحهٔ بعد")),
    assigned && assignedExerciseList(assigned, EXERCISE_SECTIONS[exerciseScope],
      () => panel.isConnected && load(page)));
  }

  zoneControls();
  await load(1);
}

export const plannerTab = { id: "planner", label: "برنامه‌ریز", render: renderPlanner };
