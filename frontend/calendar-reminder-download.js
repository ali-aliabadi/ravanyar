import { busy, download, field, h } from "./lib.js";

export function calendarReminderDownload(path, filename, startLabel) {
  const offset = h("select", {}, h("option", { value: 0 }, startLabel),
    h("option", { value: 15 }, "۱۵ دقیقه قبل"), h("option", { value: 30, selected: true }, "۳۰ دقیقه قبل"),
    h("option", { value: 60 }, "یک ساعت قبل"));
  const button = h("button", { type: "button", class: "btn ghost small", onclick: (event) =>
    busy(event.currentTarget, () => download(`${path}?minutes_before=${offset.value}`, filename)),
  }, "افزودن به تقویم");
  return h("div", { class: "row" }, field("زمان اعلان تقویم", offset), button);
}

export function calendarReminder(path, { title = "یادآور تقویم", filename = "reminder.ics" } = {}) {
  const at = h("input", { type: "time", required: true });
  const offset = h("select", {}, h("option", { value: 0 }, "در زمان انتخاب‌شده"),
    h("option", { value: 15 }, "۱۵ دقیقه قبل"), h("option", { value: 30 }, "۳۰ دقیقه قبل"),
    h("option", { value: 60 }, "یک ساعت قبل"));
  const save = h("button", { type: "submit", class: "btn ghost small" }, "دریافت فایل تقویم");
  const form = h("form", { class: "stack" }, field("ساعت یادآوری (تهران)", at),
    field("زمان اعلان تقویم", offset), h("div", {}, save));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(save, () => download(`${path}/calendar`, filename, {
      method: "POST", body: { at: at.value, minutes_before: Number(offset.value) },
    }));
  });
  return h("details", {}, h("summary", {}, title), form);
}
