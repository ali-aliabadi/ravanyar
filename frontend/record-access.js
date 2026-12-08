import { api, busy, h } from "./lib.js";

const PATH = "/me/record/access-history";
const PAGE_SIZE = 20;
const SUBJECTS = {
  session_note: "خلاصه یا پیش‌نویس جلسه",
  session_attendance: "وضعیت برگزاری جلسه",
  shared_session_feedback: "امتیاز به‌اشتراک‌گذاشته‌شدهٔ جلسه",
  exercise: "تمرین بین جلسات",
  journal_share: "یادداشت به‌اشتراک‌گذاشته‌شده",
  referral: "خلاصهٔ ارجاع",
  care_goal: "هدف درمان",
  assessment: "نتیجهٔ ارزیابی",
  written_opinion: "پاسخ کتبی نظر دوم",
};
const timeFormatter = new Intl.DateTimeFormat("fa-IR", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Tehran",
});

export function accessHistoryPanel() {
  const body = h("div", { class: "stack" });
  const panel = h("section", { class: "card stack" },
    h("h2", {}, "سابقهٔ دسترسی درمانگران"), body);
  const open = h("button", { class: "btn ghost small", type: "button" }, "مشاهدهٔ سابقه");
  const close = h("button", { class: "btn ghost small", type: "button" }, "بستن سابقه");
  const closed = () => body.replaceChildren(h("div", {}, open));
  open.addEventListener("click", () => busy(open, () => load(1)));
  close.addEventListener("click", () => {
    latest++;
    closed();
    open.focus();
  });
  let latest = 0;
  closed();

  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, item.therapist || "درمانگر"),
        h("small", {}, SUBJECTS[item.purpose] || "پرونده")),
      h("time", { datetime: item.at }, timeFormatter.format(new Date(item.at)))));
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    body.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز دسترسی درمانگری ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد"), close));
  }
  return panel;
}
