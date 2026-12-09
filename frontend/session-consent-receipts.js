import { api, busy, confirmAction, h } from "./lib.js";

const TITLE = "سوابق رضایت خلاصهٔ هوشمند";
const timeFormat = new Intl.DateTimeFormat("fa-IR", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Tehran",
});
const stamp = (value) => h("time", { datetime: value }, timeFormat.format(new Date(value)));

export function sessionConsentReceiptLink(id, from) {
  return h("a", { class: "btn ghost small", href: `#${from}/consent/${encodeURIComponent(id)}` }, TITLE);
}

export async function renderSessionConsentReceipts(view, id, from) {
  const path = `/bookings/${encodeURIComponent(id)}/ai-consent`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" },
    h("p", { class: "muted" }, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, TITLE),
    h("p", {}, "فقط انتخاب‌های حساب شما برای همین جلسه نمایش داده می‌شوند."),
    h("a", { class: "btn ghost small", href: `#${from}` }, "بازگشت")), panel);

  async function load() {
    const rows = await api("GET", `${path}/history`);
    if (!panel.isConnected) return;
    const receipts = rows.map((row) => h("li", {}, h("div", { class: "meta" },
      h("strong", {}, "نسخهٔ رضایت‌نامه ", h("bdi", { dir: "ltr" }, row.version)),
      h("small", {}, "ثبت رضایت در ", stamp(row.given_at)),
      row.withdrawn_at && h("small", {}, "پس گرفتن رضایت در ", stamp(row.withdrawn_at)))));
    const label = "پس گرفتن رضایت این جلسه";
    const withdraw = rows.some((row) => !row.withdrawn_at) && h("button", {
      class: "btn ghost small", type: "button", onclick: async (event) => {
        const button = event.currentTarget;
        const confirmed = await confirmAction(label,
          "با پس گرفتن رضایت، پردازش بعدی متوقف می‌شود و پیش‌نویس تأییدنشده پاک می‌شود. خلاصهٔ تأییدشده در پرونده باقی می‌ماند.", label);
        if (!confirmed || !button.isConnected) return;
        await busy(button, async () => {
          await api("PUT", path, { enabled: false });
          if (panel.isConnected) await load();
        });
      },
    }, label);
    panel.replaceChildren(receipts.length ? h("ul", { class: "docs" }, receipts)
      : h("p", {}, "رضایتی برای خلاصهٔ هوشمند این جلسه ثبت نکرده‌اید."),
    withdraw && h("div", {}, withdraw));
  }

  await load();
}
