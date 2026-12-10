import { api, busy, field, h } from "./lib.js";

const PATH = "/me/planner/calendar-subscription";

export function plannerSubscriptionControl() {
  const body = h("div", { class: "stack" });
  const panel = h("details", { class: "card" }, h("summary", {}, "اشتراک تقویم بیرونی"), body);
  let version;
  let active;
  let revision = 0;
  let changing = false;

  function show(password) {
    if (!panel.isConnected || !panel.open) return;
    const allow = h("input", { type: "checkbox", required: true });
    const enable = h("button", { class: "btn primary small", type: "submit" },
      active ? "ساخت رمز تازه" : "فعال کردن اشتراک");
    const disable = h("button", { class: "btn ghost small", type: "button" }, "قطع اشتراک");
    const form = h("form", { class: "stack" },
      h("div", { class: "checks" }, h("label", {}, allow, "اجازه می‌دهم تقویم انتخابی من این تاریخ‌ها را دریافت کند.")),
      h("div", { class: "row" }, enable, active && disable));
    body.replaceChildren(
      h("p", { role: "status" }, active ? "اشتراک فعال است." : "اشتراک غیرفعال است."),
      h("p", { class: "muted" }, "تقویم فقط روزهای دارای کار یا تمرینِ انجام‌نشده در ۳۰ روز آینده را با عنوان عمومی می‌بیند. برای اتصال، از تقویمی که ورود با نام کاربری و رمز را پشتیبانی می‌کند استفاده کنید."),
      password && h("div", { class: "stack" },
        field("نشانی تقویم", h("input", { readonly: true, dir: "ltr", value: new URL("/api/planner/calendar.ics", location.origin).href })),
        field("نام کاربری تقویم", h("input", { readonly: true, dir: "ltr", value: "planner" })),
        field("رمز تقویم", h("input", { readonly: true, dir: "ltr", value: password })),
        h("p", { class: "muted" }, "این رمز فقط همین‌جا نمایش داده می‌شود. آن را در تقویم انتخابی خود وارد کنید.")),
      active && h("p", { class: "muted" }, "با قطع اشتراک یا ساخت رمز تازه، دریافت تاریخ‌های بعدی متوقف می‌شود. برای حذف تاریخ‌های دریافت‌شده، اشتراک را از تقویم بیرونی هم حذف کنید."),
      form);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!allow.checked || changing) return;
      const request = revision;
      changing = true;
      busy(enable, async () => {
        try {
          const created = await api("POST", PATH, { version });
          active = true;
          show(request === revision ? created.password : null);
        } catch (error) {
          if (request !== revision) readStatus();
          throw error;
        } finally {
          changing = false;
        }
      });
    });
    disable.addEventListener("click", () => {
      if (changing) return;
      const request = revision;
      changing = true;
      busy(disable, async () => {
        try {
          await api("DELETE", PATH);
          active = false;
          show();
        } catch (error) {
          if (request !== revision) readStatus();
          throw error;
        } finally {
          changing = false;
        }
      });
    });
  }

  function readStatus() {
    if (!panel.isConnected || !panel.open) return;
    const request = revision;
    busy(null, async () => {
      const status = await api("GET", PATH);
      if (request !== revision) return;
      ({ active, version } = status);
      show();
    });
  }

  panel.addEventListener("toggle", () => {
    revision += 1;
    body.replaceChildren();
    if (!panel.open) return;
    body.append(h("p", { role: "status" }, "در حال به‌روزرسانی…"));
    if (!changing) readStatus();
  });
  return panel;
}
