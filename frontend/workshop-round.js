import { api, busy, fa, faTime, field, h } from "./lib.js";

export function workshopRound(identity, organizer = false) {
  const prefix = organizer ? "/therapist/workshops" : "/workshops";
  const path = `${prefix}/${encodeURIComponent(identity)}/breakout-round`;
  const summary = h("summary", {}, "زمان تمرین گروهی");
  const content = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, content);
  let latest = 0;
  let timer;

  async function load() {
    const request = ++latest;
    clearTimeout(timer);
    const round = await api("GET", path);
    if (!panel.isConnected || !panel.open || request !== latest) return;
    const refresh = h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, load) }, "بازخوانی زمان");
    const duration = h("select", {}, [5, 10, 15, 20].map((minutes) =>
      h("option", { value: minutes, selected: minutes === 10 }, `${fa(minutes)} دقیقه`)));
    const start = h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, async () => {
        await api("POST", path, { minutes: Number(duration.value) });
        if (panel.isConnected && panel.open) await load();
      }),
    }, "شروع تمرین");
    const stop = h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, async () => {
        await api("DELETE", path);
        if (panel.isConnected && panel.open) await load();
      }),
    }, "پایان تمرین");
    content.replaceChildren(round.ends_at
      ? h("p", {}, "تمرین تا ساعت ", h("time", { datetime: round.ends_at }, faTime(round.ends_at)), " ادامه دارد.")
      : h("p", { class: "muted" }, "تمرین گروهی فعالی در جریان نیست."),
    h("div", { class: "row" }, refresh, organizer && round.ends_at && stop,
      organizer && round.can_start && field("مدت تمرین", duration), organizer && round.can_start && start));
    if (round.ends_at) {
      const remaining = Date.parse(round.ends_at) - Date.now();
      if (remaining > 0) timer = setTimeout(() => {
        if (panel.isConnected && panel.open) busy(summary, load);
      }, remaining + 1000);
    }
  }
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, load);
    else {
      latest++;
      clearTimeout(timer);
      content.replaceChildren();
    }
  });
  return panel;
}
