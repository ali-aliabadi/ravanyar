import { api, busy, confirmAction, h } from "./lib.js";

const NOTICE = "این نوبت فقط برای گفت‌وگوی حضوری همین کارگاه است. نام شما در صف نمایش داده نمی‌شود.";

export function hasAcademicTurns(item) {
  const now = Date.now();
  return item.delivery === "in_person" && (item.study_case || item.research_reading)
    && Date.parse(item.start_at) <= now && now < Date.parse(item.end_at);
}

export function workshopTurns(identity, organizer = false) {
  const base = `/workshops/${encodeURIComponent(identity)}/discussion-turn`;
  const path = organizer ? `/therapist${base}s` : base;
  const summary = h("summary", {}, "نوبت گفت‌وگوی حضوری");
  const body = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, body);
  let timer = 0;
  let latest = 0;
  let last = "";
  let changing = false;

  const open = () => panel.open && panel.isConnected;

  function action(label, method, endpoint, payload) {
    const control = h("button", { type: "button", class: "btn ghost small" }, label);
    control.addEventListener("click", async () => {
      if (changing) return;
      changing = true;
      latest += 1;
      try {
        if (payload && !await confirmAction(label, NOTICE, "درخواست نوبت")) return;
        if (!control.isConnected) return;
        await busy(control, async () => {
          await api(method, endpoint, payload);
          if (open()) await load();
        });
      } finally {
        changing = false;
      }
    });
    return control;
  }

  async function load() {
    const request = ++latest;
    const state = await api("GET", path).catch((error) => {
      if (error.status === 404) return null;
      throw error;
    });
    if (!open() || request !== latest) return;
    if (!state) {
      panel.hidden = true;
      body.replaceChildren();
      clearInterval(timer);
      return;
    }
    const signature = JSON.stringify(state);
    if (signature === last) return;
    last = signature;
    if (organizer) {
      const ticket = state.called || state.waiting;
      body.replaceChildren(h("p", {}, state.called ? "نوبت یک شرکت‌کننده باز است." : state.waiting
        ? "یک درخواست در صف آماده است." : "درخواست نوبتی در صف نیست."),
      ticket && action(state.called ? "پایان این نوبت" : "فراخوانی نفر بعدی",
        state.called ? "DELETE" : "PUT", `${path}/${encodeURIComponent(ticket)}`));
      return;
    }
    const queued = state.state !== "none";
    body.replaceChildren(h("p", {}, state.state === "called" ? "اکنون نوبت شماست." : queued
      ? "در صف نوبت هستید." : NOTICE),
    queued ? action("پس گرفتن درخواست نوبت", "DELETE", path)
      : action("درخواست نوبت", "PUT", path, { version: state.version }));
  }

  panel.addEventListener("toggle", () => {
    clearInterval(timer);
    latest += 1;
    last = "";
    if (!panel.open) return body.replaceChildren();
    busy(summary, load);
    timer = setInterval(() => {
      if (!open()) return clearInterval(timer);
      if (!document.hidden && !changing) load().catch(() => {});
    }, 5_000);
  });
  return panel;
}
