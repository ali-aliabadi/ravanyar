import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";

const CATEGORIES = {
  join: "مشکل ورود به اتاق",
  audio: "مشکل صدا",
  video: "مشکل تصویر",
  connection: "قطعی یا ناپایداری ارتباط",
  other_technical: "مشکل فنی دیگر",
};

export function technicalReportLink(bookingId, tab) {
  return h("a", { class: "btn ghost small", href: `#${tab}/support/${encodeURIComponent(bookingId)}` },
    "گزارش مشکل فنی");
}

export async function renderTechnicalReport(view, bookingId, tab) {
  const path = `/bookings/${encodeURIComponent(bookingId)}/technical-report`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "گزارش مشکل فنی"),
    h("a", { class: "btn ghost small", href: `#${tab}` }, "بازگشت به جلسه‌ها")), panel);

  async function load() {
    const report = await api("GET", path);
    if (!panel.isConnected) return;
    const category = h("select", { required: true },
      h("option", { value: "" }, "انتخاب نوع مشکل"),
      Object.entries(CATEGORIES).map(([value, label]) => h("option", { value }, label)));
    category.value = report.category ?? "";
    const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت گزارش");
    const form = h("form", { class: "stack" }, field("نوع مشکل فنی", category), h("div", {}, save));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        await api("PUT", path, { category: category.value });
        if (panel.isConnected) await load();
      });
    });
    const remove = h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
      const button = event.currentTarget;
      if (!await confirmAction("پس گرفتن گزارش", "گزارش فنی شما حذف می‌شود.", "پس گرفتن") || !button.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", path);
        if (panel.isConnected) await load();
      });
    } }, "پس گرفتن گزارش");
    panel.replaceChildren(
      report.category && h("div", { class: "row" },
        h("p", { role: "status" }, `گزارش ثبت شد: ${CATEGORIES[report.category]}، ${faDateTime(report.submitted_at)}`),
        remove),
      report.can_submit ? form : h("p", { class: "muted" }, "ثبت گزارش جدید برای این نوبت در دسترس نیست."));
  }
  await load();
}
