import { $, api, h, tehranDay, tehranIso } from "./lib.js";
import { shiftDay } from "./planner-dates.js";

let enabled = false;
let eligibleScreen = false;
let dismissedDay = "";
let generation = 0;
let midnightTimer = 0;

function hide() {
  generation += 1;
  clearTimeout(midnightTimer);
  const panel = $("planner-reminder");
  panel.hidden = true;
  panel.replaceChildren();
  return panel;
}

function refresh() {
  const panel = hide();
  if (!enabled || !eligibleScreen || document.hidden) return;
  const now = Date.now();
  const day = tehranDay(now);
  const midnight = Date.parse(tehranIso(shiftDay(day, 1), "00:00"));
  midnightTimer = setTimeout(refresh, Math.max(1000, midnight - now));
  if (dismissedDay === day) return;
  const request = generation;
  api("GET", "/me/planner/today-reminder?include_exercises=true").then(({ due }) => {
    if (request !== generation || !due) return;
    panel.replaceChildren(h("div", { class: "row" },
      h("span", {}, "برای امروز کار انجام‌نشده دارید."),
      h("a", { class: "btn primary small", href: "#planner/today" }, "باز کردن کارهای امروز"),
      h("button", { type: "button", class: "btn ghost small", onclick: () => {
        dismissedDay = day;
        refresh();
      } }, "پنهان کردن تا فردا")));
    panel.hidden = false;
  }).catch(() => {});
}

export function showPlannerReminderOn(eligible) {
  eligibleScreen = eligible;
  refresh();
}

export function forgetPlannerReminder() {
  enabled = false;
  dismissedDay = "";
  showPlannerReminderOn(false);
}

export function plannerReminderControl() {
  const toggle = h("input", { type: "checkbox", checked: enabled,
    "aria-describedby": "planner-reminder-details" });
  toggle.addEventListener("change", () => {
    enabled = toggle.checked;
    dismissedDay = "";
    refresh();
  });
  return h("div", { class: "stack" },
    h("div", { class: "checks" }, h("label", {}, toggle, "یادآور درون برنامه برای کارها و تمرین‌های امروز")),
    h("p", { id: "planner-reminder-details", class: "muted" },
      "یادآور فقط در همین صفحهٔ مرورگر و تا زمان خروج از حساب یا بارگذاری دوباره فعال است."));
}

window.addEventListener("focus", refresh);
document.addEventListener("visibilitychange", refresh);
window.addEventListener("pagehide", hide);
window.addEventListener("pageshow", (event) => { if (event.persisted) refresh(); });
