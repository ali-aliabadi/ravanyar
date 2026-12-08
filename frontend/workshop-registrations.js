import { api, busy, chip, confirmAction, download, fa, faDay, faTime, h } from "./lib.js";
import { workshopHandout, workshopInstructions } from "./workshop-instructions.js";
import { attendanceCode, workshopRunning } from "./workshop-attendance.js";

const PAGE_SIZE = 20;
export const DELIVERY = { online: "آنلاین", in_person: "حضوری", hybrid: "آنلاین و حضوری" };
const STATUS = {
  reserved: ["صندلی رزرو شد", "ok"], cancelled: ["رزرو را لغو کردید", "off"], withdrawn: ["کارگاه لغو شد", "off"],
};

export function registrationControls(item, refresh) {
  const id = item.workshop_id ?? item.id;
  const registered = item.status === "reserved" || item.registered;
  const path = `/workshops/${encodeURIComponent(id)}/registration`;
  const action = h("button", { type: "button", class: "btn ghost small" }, registered ? "لغو رزرو" : "رزرو رایگان");
  action.addEventListener("click", async () => {
    if (registered && !await confirmAction("لغو رزرو کارگاه", "با لغو رزرو، صندلی شما آزاد می‌شود.", "لغو رزرو")) return;
    if (!action.isConnected) return;
    await busy(action, async () => {
      await api(registered ? "DELETE" : "POST", path);
      if (action.isConnected) await refresh();
    });
  });
  const vacancy = item.seats_remaining;
  const calendar = registered && h("button", { type: "button", class: "btn ghost small",
    onclick: (event) => busy(event.currentTarget, () => download(`/workshops/${encodeURIComponent(id)}/calendar`, "workshop.ics")) }, "افزودن به تقویم");
  return h("div", { class: "row" }, registered && chip("رزرو شده", "ok"),
    !registered && vacancy === 0 && chip("ظرفیت تکمیل", "off"),
    !registered && vacancy > 0 && h("small", {}, `${fa(vacancy)} صندلی آزاد`),
    (registered || vacancy > 0) && action, calendar);
}

export async function renderWorkshopRegistrations(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "رزروهای کارگاه"),
    h("a", { class: "btn ghost small", href: "#workshops" }, "دیدن کارگاه‌ها")), panel);
  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `/me/workshop-registrations?page=${page}`);
    if (request !== latest || !panel.isConnected) return;
    const rows = items.map((item) => {
      const ended = Date.parse(item.end_at) <= Date.now();
      const attended = Boolean(item.attended_at) && item.status !== "cancelled";
      const id = encodeURIComponent(item.workshop_id);
      return h("li", {}, h("div", { class: "meta", dir: "auto" },
        h("strong", {}, item.title), h("small", {}, `${faDay(item.start_at)}، ساعت ${faTime(item.start_at)}`),
        DELIVERY[item.delivery] && chip(DELIVERY[item.delivery])),
        item.status === "reserved" && Date.parse(item.start_at) > Date.now()
          ? registrationControls(item, () => load(page)) : chip(...STATUS[item.status]),
        item.status === "reserved" && Date.parse(item.end_at) > Date.now()
          && workshopInstructions(`/workshops/${id}/instructions`),
        item.status === "reserved" && (!ended || attended) && workshopHandout(`/workshops/${id}/handout`),
        attended ? chip("حضور ثبت شد", "ok")
          : item.status === "reserved" && workshopRunning(item) && attendanceCode(item.workshop_id),
        attended && ended && h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: `#workshops/certificate/${id}` }, "گواهی حضور"),
          h("a", { class: "btn ghost small", href: `#workshops/feedback/${id}` }, "ارزیابی کارگاه")));
    });
    const go = (next, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(next)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز کارگاهی رزرو نکرده‌اید."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load(1);
}
