import { api, fa, h } from "./lib.js";
import { SHOW_POST_MVP } from "./mvp.js";

const dateFormat = new Intl.DateTimeFormat("fa-IR", {
  dateStyle: "long", timeZone: "UTC", calendar: "gregory",
});

async function renderMetrics(view) {
  const report = h("section", { class: "card stack", "aria-live": "polite" }, h("p", {}, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "آمار روان‌یار")), report);
  const { appointments, learning } = await api("GET", "/admin/product-metrics");
  if (!report.isConnected) return;
  const date = (value) => h("time", { datetime: value }, dateFormat.format(new Date(value)));
  const metric = (label, value, suffix = "") => h("div", {}, h("dt", {}, label),
    h("dd", {}, value === null ? "دادهٔ کافی وجود ندارد" : `${fa(value.toLocaleString("fa-IR"))}${suffix}`));
  report.replaceChildren(
    h("p", { class: "muted" }, "از ", date(appointments.first_day), " تا ", date(appointments.last_day)),
    h("h2", {}, "نوبت‌ها"),
    h("dl", { class: "rows" },
      metric("نوبت‌های ثبت‌شده", appointments.appointments),
      metric("نوبت‌های لغوشده", appointments.cancellation_percent, "٪"),
      metric("ثبت وضعیت برگزاری برای نوبت‌های لغونشده", appointments.attendance_record_percent, "٪")));
  if (SHOW_POST_MVP) report.append(
    h("h2", {}, "بسته‌های آموزشی آزمایشی"),
    h("dl", { class: "rows" },
      metric("تلاش برای خرید", learning.attempts),
      metric("خریدهای منجر به دسترسی", learning.granted_percent, "٪"),
      metric("درس‌های کامل‌شده به اعلام خریدار", learning.completed_percent, "٪")));
}

export const appointmentMetricsTab = { id: "appointment-metrics", label: "آمار روان‌یار", render: renderMetrics };
