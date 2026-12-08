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
