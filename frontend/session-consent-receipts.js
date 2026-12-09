import { api, h } from "./lib.js";

const TITLE = "سوابق رضایت خلاصهٔ هوشمند";
const timeFormat = new Intl.DateTimeFormat("fa-IR", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Tehran",
});
const stamp = (value) => h("time", { datetime: value }, timeFormat.format(new Date(value)));

export function sessionConsentReceiptLink(id, from) {
  return h("a", { class: "btn ghost small", href: `#${from}/consent/${encodeURIComponent(id)}` }, TITLE);
}

export async function renderSessionConsentReceipts(view, id, from) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" },
    h("p", { class: "muted" }, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, TITLE),
    h("p", {}, "فقط انتخاب‌های حساب شما برای همین جلسه نمایش داده می‌شوند."),
    h("a", { class: "btn ghost small", href: `#${from}` }, "بازگشت")), panel);
  const rows = await api("GET", `/bookings/${encodeURIComponent(id)}/ai-consent/history`);
  if (!panel.isConnected) return;
  panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows.map((row) =>
    h("li", {}, h("div", { class: "meta" },
      h("strong", {}, "نسخهٔ رضایت‌نامه ", h("bdi", { dir: "ltr" }, row.version)),
      h("small", {}, "ثبت رضایت در ", stamp(row.given_at)),
      row.withdrawn_at && h("small", {}, "پس گرفتن رضایت در ", stamp(row.withdrawn_at))))))
    : h("p", {}, "رضایتی برای خلاصهٔ هوشمند این جلسه ثبت نکرده‌اید."));
}
