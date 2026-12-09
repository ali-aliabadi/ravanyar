import { api, fa, h } from "./lib.js";

const dateFormat = new Intl.DateTimeFormat("fa-IR", {
  dateStyle: "long", timeZone: "UTC", calendar: "gregory",
});

async function renderMetrics(view) {
  const report = h("section", { class: "card stack", "aria-live": "polite" }, h("p", {}, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "آمار نوبت‌ها")), report);
  const month = await api("GET", "/admin/appointment-metrics");
  if (!report.isConnected) return;
  const date = (value) => h("time", { datetime: value }, dateFormat.format(new Date(value)));
  const metric = (label, value, suffix = "") => h("div", {}, h("dt", {}, label),
    h("dd", {}, value === null ? "دادهٔ کافی وجود ندارد" : `${fa(value.toLocaleString("fa-IR"))}${suffix}`));
  report.replaceChildren(
    h("p", { class: "muted" }, "از ", date(month.first_day), " تا ", date(month.last_day)),
    h("dl", { class: "rows" },
      metric("نوبت‌های ثبت‌شده", month.appointments),
      metric("نوبت‌های لغوشده", month.cancellation_percent, "٪"),
      metric("ثبت وضعیت برگزاری برای نوبت‌های لغونشده", month.attendance_record_percent, "٪")));
}

export const appointmentMetricsTab = { id: "appointment-metrics", label: "آمار نوبت‌ها", render: renderMetrics };
