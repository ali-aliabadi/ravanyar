import { $, api, faDay, faTime, h } from "./lib.js";

let activeRole = null;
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
  if (!panel || !activeRole || document.hidden) return;
  const therapist = activeRole === "therapist";
  const current = request;
  api("GET", "/me/appointment-reminder").then((session) => {
    if (current !== request || !session) return;
    const now = Date.now();
    const remindAt = Date.parse(session.reminds_at);
    const joinAt = Date.parse(session.joins_at);
    const closeAt = Date.parse(session.closes_at);
    const startsAt = Date.parse(session.starts_at);
    const id = encodeURIComponent(session.booking_id);
    if (remindAt <= now && now < closeAt) {
      panel.replaceChildren(h("div", { class: "row" },
        h("span", {}, "نوبت آنلاین شما ", h("time", { datetime: session.starts_at },
          `${faDay(session.starts_at)}، ساعت ${faTime(session.starts_at)}`)),
        therapist && now < startsAt && h("a", { class: "btn ghost small",
          href: `#slots/prepare/${id}` }, "آمادگی برای جلسه"),
        joinAt <= now && h("a", { class: "btn primary small",
          href: `#${therapist ? "slots" : "bookings"}/call/${id}` }, "ورود به جلسه")));
      panel.hidden = false;
    }
    const boundary = [remindAt, joinAt, startsAt, closeAt].find((time) => now < time);
    if (boundary) timer = setTimeout(refresh, Math.min(boundary - now, 2_147_483_647));
  }).catch(() => {});
}

export function watchAppointmentReminder(role) {
  activeRole = role === "client" || role === "therapist" ? role : null;
  refresh();
}

window.addEventListener("focus", () => { if (activeRole) refresh(); });
document.addEventListener("visibilitychange", () => { if (activeRole) refresh(); });
window.addEventListener("pagehide", clear);
window.addEventListener("pageshow", (event) => { if (event.persisted && activeRole) refresh(); });
