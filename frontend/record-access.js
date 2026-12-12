import { api, busy, fa, field, h } from "./lib.js";
import { SHOW_POST_MVP } from "./mvp.js";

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
  const purpose = h("select", { name: "access_purpose" }, h("option", { value: "" }, "همهٔ دسترسی‌ها"),
    Object.entries(SUBJECTS)
      .filter(([key]) => SHOW_POST_MVP || !["shared_session_feedback", "referral", "assessment", "written_opinion"].includes(key))
      .map(([value, label]) => h("option", { value }, label)));
  const days = h("select", { name: "access_days" }, h("option", { value: "" }, "همهٔ تاریخ‌ها"),
    [7, 30, 90].map((value) => h("option", { value }, `${fa(value)} روز اخیر`)));
  const filters = h("div", { class: "row" }, field("نوع دسترسی", purpose), field("بازهٔ دسترسی (تهران)", days));
  const results = h("div", { class: "stack", "aria-live": "polite" });
  const closed = () => {
    purpose.value = "";
    days.value = "";
    results.replaceChildren();
    body.replaceChildren(h("div", {}, open));
  };
  open.addEventListener("click", () => busy(open, () => load(1)));
  close.addEventListener("click", () => {
    latest++;
    closed();
    open.focus();
  });
  for (const select of [purpose, days]) select.addEventListener("change", () => busy(null, () => load(1)));
  let latest = 0;
  closed();

  async function load(page) {
    const request = ++latest;
    const { items, count } = purpose.value || days.value
      ? await api("POST", `${PATH}/browse?page=${page}`, {
        purpose: purpose.value || null, days: days.value ? Number(days.value) : null,
      })
      : await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, item.therapist || "درمانگر"),
        h("small", {}, SUBJECTS[item.purpose] || "پرونده")),
      h("time", { datetime: item.at }, timeFormatter.format(new Date(item.at)))));
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    if (!results.isConnected) body.replaceChildren(filters, results);
    results.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, days.value ? "دسترسی‌ای در این بازه ثبت نشده است."
        : purpose.value ? "دسترسی‌ای از این نوع ثبت نشده است." : "هنوز دسترسی درمانگری ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد"), close));
  }
  return panel;
}
