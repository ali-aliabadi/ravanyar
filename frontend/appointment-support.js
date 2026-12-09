import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";

const TECHNICAL_CATEGORIES = {
  join: "مشکل ورود به اتاق",
  audio: "مشکل صدا",
  video: "مشکل تصویر",
  connection: "قطعی یا ناپایداری ارتباط",
  other_technical: "مشکل فنی دیگر",
};
const SCHEDULING_CATEGORY = { scheduling: "مشکل تعیین یا تغییر زمان نوبت" };
const SCHEDULING_CATEGORIES = { ...SCHEDULING_CATEGORY, late_start: "دیر شروع شدن جلسه" };
const MISSED_SESSION_CATEGORY = { missed_session: "برگزار نشدن جلسه" };
export const REPORT_CATEGORIES = { ...TECHNICAL_CATEGORIES, ...SCHEDULING_CATEGORIES, ...MISSED_SESSION_CATEGORY };

export function technicalReportLink(bookingId, tab) {
  return h("a", { class: "btn ghost small", href: `#${tab}/support/${encodeURIComponent(bookingId)}` },
    "گزارش مشکل نوبت");
}

export async function renderTechnicalReport(view, bookingId, tab) {
  const path = `/bookings/${encodeURIComponent(bookingId)}/technical-report`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "گزارش مشکل نوبت"),
    h("a", { class: "btn ghost small", href: `#${tab}` }, "بازگشت به جلسه‌ها")), panel);

  async function load() {
    const report = await api("GET", path);
    if (!panel.isConnected) return;
    const options = (label, items) => h("optgroup", { label },
      Object.entries(items).map(([value, title]) => h("option", { value }, title)));
    const scheduling = report.can_report_missed
      ? { ...SCHEDULING_CATEGORIES, ...MISSED_SESSION_CATEGORY } : SCHEDULING_CATEGORIES;
    const category = h("select", { required: true },
      h("option", { value: "" }, "انتخاب نوع مشکل"),
      !report.scheduling_only && options("ورود و اتصال", TECHNICAL_CATEGORIES),
      options("زمان‌بندی", report.scheduling_only ? SCHEDULING_CATEGORY : scheduling));
    category.value = report.category ?? "";
    const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت گزارش");
    const form = h("form", { class: "stack" }, field("نوع مشکل نوبت", category), h("div", {}, save));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        await api("PUT", path, { category: category.value });
        if (panel.isConnected) await load();
      });
    });
    const remove = h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
      const button = event.currentTarget;
      if (!await confirmAction("پس گرفتن گزارش", "گزارش شما حذف می‌شود.", "پس گرفتن") || !button.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", path);
        if (panel.isConnected) await load();
      });
    } }, "پس گرفتن گزارش");
    const shared = Boolean(report.shared_at);
    const shareText = shared ? "لغو ارسال برای بررسی" : "ارسال برای بررسی";
    const share = h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
      const button = event.currentTarget;
      const explanation = shared ? "نوع مشکل دیگر برای بررسی در دسترس نخواهد بود."
        : "پشتیبانی داخلی فقط نوع انتخاب‌شده و زمان ارسال را می‌بیند.";
      if (!await confirmAction(shareText, explanation, shareText) || !button.isConnected) return;
      await busy(button, async () => {
        if (shared) await api("DELETE", `${path}/review`);
        else await api("PUT", `${path}/review`, { version: report.review_version, category: report.category });
        if (panel.isConnected) await load();
      });
    } }, shareText);
    panel.replaceChildren(
      report.category && h("div", { class: "row" },
        h("p", { role: "status" }, `گزارش ${REPORT_CATEGORIES[report.category]} در ${faDateTime(report.submitted_at)} ثبت شد.`),
        share, remove),
      shared && h("p", {}, report.reviewed_at ? "بررسی گزارش ثبت شد." : "در صف بررسی"),
      report.can_submit ? form : h("p", { class: "muted" }, "ثبت گزارش جدید برای این نوبت در دسترس نیست."));
  }
  await load();
}
