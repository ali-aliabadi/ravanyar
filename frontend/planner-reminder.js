import { $, api, busy, field, h, tehranDay, toast } from "./lib.js";

const PATH = "/me/planner/reminder";
const WEEKDAYS = [[6, "شنبه"], [0, "یکشنبه"], [1, "دوشنبه"], [2, "سه‌شنبه"],
  [3, "چهارشنبه"], [4, "پنجشنبه"], [5, "جمعه"]];
let eligibleScreen = false;
let generation = 0;
let nextTimer;

function hide() {
  generation += 1;
  clearTimeout(nextTimer);
  const panel = $("planner-reminder");
  panel.hidden = true;
  panel.replaceChildren();
  return panel;
}

function refresh() {
  const panel = hide();
  if (!eligibleScreen || document.hidden) return;
  const request = generation;
  api("GET", `${PATH}?include_due=true`).then(({ due, check_at, server_now }) => {
    if (request !== generation || document.hidden) return;
    if (check_at) {
      const delay = Date.parse(check_at) - Date.parse(server_now);
      nextTimer = setTimeout(refresh, Math.max(1000, delay));
    }
    if (!due) return;
    const dismiss = h("button", { class: "btn ghost small", type: "button" }, "پنهان کردن تا فردا");
    dismiss.addEventListener("click", () => busy(dismiss, async () => {
      await api("POST", `${PATH}/dismiss`, { day: tehranDay(server_now) });
      refresh();
    }));
    panel.replaceChildren(h("div", { class: "row" },
      h("span", {}, "برای امروز کار انجام‌نشده دارید."),
      h("a", { class: "btn primary small", href: "#planner/today" }, "باز کردن کارهای امروز"),
      dismiss));
    panel.hidden = false;
  }).catch(() => {});
}

export function showPlannerReminderOn(eligible) {
  eligibleScreen = eligible;
  refresh();
}

export function forgetPlannerReminder() {
  showPlannerReminderOn(false);
}

export function plannerReminderControl() {
  const toggle = h("input", { type: "checkbox", "aria-describedby": "planner-reminder-details" });
  const time = h("input", { type: "time", value: "09:00", required: true, disabled: true });
  const weekdays = WEEKDAYS.map(([day, label]) => {
    const input = h("input", { type: "checkbox", value: day, checked: true, name: "weekday" });
    return { day, input, field: h("label", {}, input, label) };
  });
  const days = h("fieldset", { disabled: true }, h("legend", {}, "روزهای یادآور"),
    h("div", { class: "checks" }, weekdays.map((day) => day.field)));
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ یادآور");
  const settings = h("fieldset", { class: "stack", disabled: true },
    h("legend", {}, "یادآور برنامه‌ریز"),
    h("div", { class: "checks" }, h("label", {}, toggle, "یادآور درون برنامه برای کارها و تمرین‌های امروز")),
    field("ساعت یادآور به وقت تهران", time),
    days,
    h("p", { id: "planner-reminder-details", class: "muted" },
      "روزها و ساعت برای حساب شما ذخیره می‌شوند. یادآور فقط وقتی برنامه باز و قابل مشاهده است نمایش داده می‌شود."),
    h("div", {}, save));
  const form = h("form", {}, settings);
  toggle.addEventListener("change", () => { days.disabled = time.disabled = !toggle.checked; });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (settings.disabled) return;
    const at = toggle.checked ? time.value : null;
    const selected = weekdays.filter(({ input }) => input.checked).map(({ day }) => day);
    if (at && !selected.length) return toast("دست‌کم یک روز برای یادآور انتخاب کنید.");
    settings.disabled = true;
    busy(save, async () => {
      try {
        await api("PUT", PATH, { at, weekdays: at ? selected : null });
        if (form.isConnected) toast("تنظیم یادآور ذخیره شد.", true);
      } finally {
        settings.disabled = false;
      }
    });
  });
  busy(null, async () => {
    const { at, weekdays: selected } = await api("GET", PATH);
    if (!form.isConnected) return;
    toggle.checked = Boolean(at);
    days.disabled = time.disabled = !at;
    if (at) time.value = at;
    for (const { day, input } of weekdays) input.checked = selected?.includes(day) ?? true;
    settings.disabled = false;
  });
  return form;
}

window.addEventListener("focus", refresh);
document.addEventListener("visibilitychange", refresh);
window.addEventListener("pagehide", hide);
window.addEventListener("pageshow", (event) => { if (event.persisted) refresh(); });
