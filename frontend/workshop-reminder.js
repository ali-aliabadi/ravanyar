import { $, api, h } from "./lib.js";

const REGISTRATIONS = "#workshops/registrations";
const LEAD = 30 * 60 * 1000;
const RECHECK = 60 * 1000;
let enabled = false;
let eligible = false;
let generation = 0;
let timer = 0;

function clear() {
  generation += 1;
  clearTimeout(timer);
  const panel = $("workshop-reminder");
  panel.hidden = true;
  panel.replaceChildren();
  return panel;
}

export function refreshWorkshopReminder() {
  if (!enabled || !eligible || document.hidden) { clear(); return; }
  const panel = $("workshop-reminder");
  const request = ++generation;
  clearTimeout(timer);
  timer = setTimeout(refreshWorkshopReminder, RECHECK);
  api("GET", "/me/workshop-reminder").then(({ starts_at }) => {
    if (request !== generation) return;
    const remaining = Date.parse(starts_at) - Date.now();
    const due = remaining > 0 && remaining <= LEAD;
    if (!due) {
      panel.hidden = true;
      panel.replaceChildren();
    } else if (panel.hidden) {
      panel.replaceChildren(h("div", { class: "row" },
        h("span", {}, "یک کارگاه رزروشده تا ۳۰ دقیقهٔ دیگر آغاز می‌شود."),
        location.hash !== REGISTRATIONS && h("a", { class: "btn primary small", href: REGISTRATIONS }, "رزروهای کارگاه")));
      panel.hidden = false;
    }
    const boundary = due ? remaining : remaining - LEAD;
    if (boundary > 0 && boundary < RECHECK) {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (due) clear();
        refreshWorkshopReminder();
      }, boundary);
    }
  }).catch(() => {
    if (request !== generation) return;
    panel.hidden = true;
    panel.replaceChildren();
  });
}

export function showWorkshopReminderOn(screen) {
  eligible = screen;
  clear();
  refreshWorkshopReminder();
}

export function forgetWorkshopReminder() {
  enabled = false;
  showWorkshopReminderOn(false);
}

export function workshopReminderControl() {
  const toggle = h("input", { type: "checkbox", name: "workshop_reminder", checked: enabled,
    "aria-describedby": "workshop-reminder-details" });
  toggle.addEventListener("change", () => {
    enabled = toggle.checked;
    refreshWorkshopReminder();
  });
  return h("div", { class: "card stack" }, h("div", { class: "checks" },
    h("label", {}, toggle, "یادآور درون برنامه برای کارگاه‌ها")),
    h("p", { id: "workshop-reminder-details", class: "muted" },
      "از ۳۰ دقیقه پیش از شروع، در همین صفحهٔ مرورگر یادآوری می‌بینید. با خروج یا بارگذاری دوباره خاموش می‌شود."));
}

window.addEventListener("focus", refreshWorkshopReminder);
document.addEventListener("visibilitychange", refreshWorkshopReminder);
window.addEventListener("pagehide", clear);
window.addEventListener("pageshow", (event) => { if (event.persisted) refreshWorkshopReminder(); });
