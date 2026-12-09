import { $, api, faDay, faTime, h } from "./lib.js";

let enabled = false;
let request = 0;
let timer = 0;

function clear() {
  request += 1;
  clearTimeout(timer);
  const panel = $("appointment-reminder");
  if (!panel) return null;
  panel.hidden = true;
  panel.replaceChildren();
  return panel;
}

function refresh() {
  const panel = clear();
  if (!panel || !enabled || document.hidden) return;
  const current = request;
  api("GET", "/me/appointment-reminder").then((session) => {
    if (current !== request || !session) return;
    const now = Date.now();
    const remindAt = Date.parse(session.reminds_at);
    const joinAt = Date.parse(session.joins_at);
    const closeAt = Date.parse(session.closes_at);
    if (remindAt <= now && now < closeAt) {
      panel.replaceChildren(h("div", { class: "row" },
        h("span", {}, "نوبت آنلاین شما ", h("time", { datetime: session.starts_at },
          `${faDay(session.starts_at)}، ساعت ${faTime(session.starts_at)}`)),
        joinAt <= now && h("a", { class: "btn primary small",
          href: `#bookings/call/${encodeURIComponent(session.booking_id)}` }, "ورود به جلسه")));
      panel.hidden = false;
    }
    const boundary = [remindAt, joinAt, closeAt].find((time) => now < time);
    if (boundary) timer = setTimeout(refresh, Math.min(boundary - now, 2_147_483_647));
  }).catch(() => {});
}

export function watchAppointmentReminder(active) {
  enabled = active;
  refresh();
}

window.addEventListener("focus", () => { if (enabled) refresh(); });
document.addEventListener("visibilitychange", () => { if (enabled) refresh(); });
window.addEventListener("pagehide", clear);
window.addEventListener("pageshow", (event) => { if (event.persisted && enabled) refresh(); });
