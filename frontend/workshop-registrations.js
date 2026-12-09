import { api, busy, chip, confirmAction, fa, faDateTime, faDay, faTime, field, h } from "./lib.js";
import { calendarReminderDownload } from "./calendar-reminder-download.js";
import { workshopBreakoutExercise, workshopFollowUp, workshopHandout, workshopInstructions, workshopRecap } from "./workshop-instructions.js";
import { attendanceCode, workshopRunning } from "./workshop-attendance.js";
import { WORKSHOP_CHECKOUTS, workshopCheckoutButton } from "./workshop-checkout.js";
import { workshopRosterChoice } from "./workshop-roster.js";
import { workshopRound } from "./workshop-round.js";
import { workshopAgenda } from "./workshop-agenda.js";
import { studyCaseLink } from "./study-cases.js";
import { researchReadingLink } from "./research-readings.js";
import { workshopDiscussion } from "./workshop-discussion.js";
import { hasAcademicTurns, workshopTurns } from "./workshop-turn-queue.js";
import { workshopBroadcastLink } from "./workshop-broadcast.js";
import { refreshWorkshopReminder, workshopReminderControl } from "./workshop-reminder.js";

const PAGE_SIZE = 20;
export const DELIVERY = { online: "آنلاین", in_person: "حضوری", hybrid: "آنلاین و حضوری" };
const STATUS = {
  reserved: ["صندلی رزرو شد", "ok"], cancelled: ["رزرو را لغو کردید", "off"], withdrawn: ["کارگاه لغو شد", "off"],
};

export function registrationControls(item, refresh, sandbox = false) {
  const id = item.workshop_id ?? item.id;
  const registered = item.status === "reserved" || item.registered;
  const path = `/workshops/${encodeURIComponent(id)}/registration`;
  const action = h("button", { type: "button", class: "btn ghost small" }, registered ? "لغو رزرو" : "رزرو رایگان");
  action.addEventListener("click", () => busy(action, async () => {
    if (registered) {
      const text = item.price_rial ? "با لغو رزرو، صندلی شما آزاد می‌شود. این کار بازپرداخت ثبت نمی‌کند."
        : "با لغو رزرو، صندلی شما آزاد می‌شود.";
      if (!await confirmAction("لغو رزرو کارگاه", text, "لغو رزرو") || !action.isConnected) return;
      await api("DELETE", path);
    } else {
      const { version, text } = await api("GET", "/workshops/participation-rules");
      if (!action.isConnected) return;
      if (!await confirmAction("قواعد شرکت در کارگاه", text, "پذیرش و رزرو") || !action.isConnected) return;
      await api("POST", path, { version });
    }
    refreshWorkshopReminder();
    if (action.isConnected) await refresh();
  }));
  const vacancy = item.seats_remaining;
  const priced = Boolean(item.price_rial);
  const calendar = registered && calendarReminderDownload(
    `/workshops/${encodeURIComponent(id)}/calendar`, "workshop.ics", "در آغاز کارگاه");
  return h("div", { class: "row" }, registered && chip("رزرو شده", "ok"),
    !registered && vacancy === 0 && !item.checkout_on_hold && chip("ظرفیت تکمیل", "off"),
    !registered && vacancy > 0 && h("small", {}, `${fa(vacancy)} صندلی آزاد`),
    !registered && priced && (vacancy > 0 || item.checkout_on_hold)
    && (sandbox || item.live_checkout_available || item.demo_checkout_available
      ? workshopCheckoutButton(item) : chip("ثبت‌نام پولی فعلاً در دسترس نیست", "off")),
    (registered || (!priced && vacancy > 0)) && action, calendar);
}

export async function renderWorkshopRegistrations(view) {
  const filter = h("select", { name: "workshop_history" }, h("option", { value: "" }, "همهٔ رزروها"),
    h("option", { value: "active" }, "پیش رو و در حال برگزاری"),
    h("option", { value: "attended" }, "پایان‌یافته با حضور ثبت‌شده"));
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "رزروهای کارگاه"),
    h("a", { class: "btn ghost small", href: WORKSHOP_CHECKOUTS }, "پرداخت‌های کارگاه"),
    h("a", { class: "btn ghost small", href: "#workshops" }, "دیدن کارگاه‌ها")),
  workshopReminderControl(), h("div", { class: "card" }, field("نمایش رزروها", filter)), panel);
  let latest = 0;
  filter.addEventListener("change", () => busy(null, () => load(1)));
  async function load(page) {
    const request = ++latest;
    const query = new URLSearchParams({ page });
    if (filter.value) query.set("view", filter.value);
    const { items, count } = await api("GET", `/me/workshop-registrations?${query}`);
    if (request !== latest || !panel.isConnected) return;
    if (page > 1 && (page - 1) * PAGE_SIZE >= count) return load(page - 1);
    const rows = items.map((item) => {
      const ended = Date.parse(item.end_at) <= Date.now();
      const attended = Boolean(item.attended_at) && item.status !== "cancelled";
      const id = encodeURIComponent(item.workshop_id);
      return h("li", {}, h("div", { class: "meta", dir: "auto" },
        h("strong", {}, item.title), h("small", {}, `${faDay(item.start_at)}، ساعت ${faTime(item.start_at)}`),
        DELIVERY[item.delivery] && chip(DELIVERY[item.delivery])),
        item.status === "reserved" && Date.parse(item.start_at) > Date.now()
          ? registrationControls(item, () => load(page)) : chip(...STATUS[item.status]),
        (item.study_case || item.research_reading) && h("div", { class: "row" },
          studyCaseLink(item.study_case), researchReadingLink(item.research_reading)),
        item.status === "reserved" && (item.study_case || item.research_reading)
          && workshopDiscussion(item.workshop_id),
        item.status === "reserved" && hasAcademicTurns(item) && workshopTurns(item.workshop_id),
        item.participation_at && h("small", { class: "muted" }, "پذیرش قواعد در ",
          h("time", { datetime: item.participation_at }, faDateTime(item.participation_at))),
        item.status === "reserved" && workshopRosterChoice(item.workshop_id),
        item.group_number && chip(`گروه تمرین ${fa(item.group_number)}`),
        item.status === "reserved" && Date.parse(item.end_at) > Date.now()
          && workshopInstructions(`/workshops/${id}/instructions`),
        item.status === "reserved" && !ended && workshopHandout(`/workshops/${id}/handout`),
        item.status === "reserved" && !ended && item.group_number
          && workshopBreakoutExercise(`/workshops/${id}/breakout-exercise`),
        item.status === "reserved" && !ended && workshopAgenda(item.workshop_id),
        item.status === "reserved" && !ended && item.group_number && workshopRound(item.workshop_id),
        item.status === "reserved" && workshopBroadcastLink(item),
        item.status === "reserved" && ended && attended && workshopFollowUp(`/workshops/${id}/handout/follow-up`),
        item.status === "reserved" && ended && attended && (item.study_case || item.research_reading)
          && workshopRecap(`/workshops/${id}/discussion-recap`),
        attended ? chip("حضور ثبت شد", "ok")
          : item.status === "reserved" && workshopRunning(item) && attendanceCode(item.workshop_id),
        attended && ended && h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: `#workshops/certificate/${id}` }, "گواهی حضور"),
          h("a", { class: "btn ghost small", href: `#workshops/feedback/${id}` }, "ارزیابی کارگاه")));
    });
    const go = (next, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(next)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, filter.value ? "رزروی در این فهرست پیدا نشد." : "هنوز کارگاهی رزرو نکرده‌اید."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load(1);
}
