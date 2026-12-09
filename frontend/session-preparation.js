import { api, busy, fa, faDay, h } from "./lib.js";

export function previousFollowUpPanel(bookingId) {
  const summary = h("summary", {}, "موضوع پیگیری از جلسهٔ قبل");
  const content = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", { class: "card" }, summary, content);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    if (!panel.open) {
      content.replaceChildren();
      return;
    }
    busy(summary, async () => {
      const result = await api("GET", `/therapist/bookings/${encodeURIComponent(bookingId)}/previous-follow-up`);
      if (!panel.isConnected || !panel.open || latest !== request) return;
      content.replaceChildren(result.text
        ? h("div", { class: "note stack" }, h("time", { datetime: result.start_at }, faDay(result.start_at)),
          h("p", { class: "exercise-text", dir: "auto" }, result.text))
        : h("p", { class: "muted" }, "برای جلسهٔ قبلی موضوع پیگیری ثبت نشده است."));
      const progress = result.exercise_progress;
      if (progress) content.append(h("p", {},
        `${fa(progress.completed)} از ${fa(progress.assigned)} تمرین جلسهٔ قبل به‌عنوان انجام‌شده ثبت شده است.`));
    });
  });
  return panel;
}
