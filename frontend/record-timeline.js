import { api, busy, fa, faDateTime, field, h } from "./lib.js";
import { SHOW_POST_MVP } from "./mvp.js";

const PAGE_SIZE = 20;
const referralLink = (event) => `#referrals/${encodeURIComponent(event.entry_id)}`;
const assessmentLink = (event) => `#record/assessments/${encodeURIComponent(event.entry_id)}`;
const sessionNoteLink = (event) => `#record/note/${encodeURIComponent(event.booking_id)}`;
const SECTIONS = {
  session_note: ["تأیید خلاصهٔ جلسه", sessionNoteLink],
  session_note_update: ["به‌روزرسانی خلاصهٔ جلسه", sessionNoteLink],
  assessment: ["ثبت ارزیابی", SHOW_POST_MVP && assessmentLink],
  goal: ["تعریف هدف درمان", () => "#record/goals"],
  exercise: ["تعیین تمرین", (event) => `#exercises/item/${encodeURIComponent(event.entry_id)}`],
  referral_shared: ["شروع دسترسی ارجاع", SHOW_POST_MVP && referralLink],
  referral_ended: ["پایان دسترسی ارجاع", SHOW_POST_MVP && referralLink],
};

export async function renderRecordTimeline(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  const filter = h("select", {}, h("option", { value: "" }, "همهٔ رویدادها"),
    Object.entries(SECTIONS).map(([kind, [label, link]]) => link && h("option", { value: kind }, label)));
  const period = h("select", { name: "timeline_days" }, h("option", { value: "" }, "همهٔ تاریخ‌ها"),
    [7, 30, 90].map((days) => h("option", { value: days }, `${fa(days)} روز اخیر`)));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "رویدادهای پرونده"),
    h("a", { class: "btn ghost small", href: "#record" }, "بازگشت به پرونده")),
    h("div", { class: "card row" }, field("نوع رویداد", filter), field("بازهٔ رویدادها (تهران)", period)), panel);
  let latest = 0;

  async function load(page) {
    const request = ++latest;
    const query = new URLSearchParams({ page });
    if (filter.value) query.set("kind", filter.value);
    if (period.value) query.set("days", period.value);
    const { items, count } = await api("GET", `/me/record/timeline?${query}`);
    if (!panel.isConnected || request !== latest) return;
    if (page > 1 && count <= (page - 1) * PAGE_SIZE) return load(page - 1);
    const rows = items.map((event) => {
      const [label, link] = SECTIONS[event.kind];
      return h("li", {}, link ? h("a", { class: "link", href: link(event) }, label) : label,
        h("time", { datetime: event.at }, faDateTime(event.at)));
    });
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, filter.value || period.value
        ? "رویدادی با این فیلترها پیدا نشد." : "هنوز رویدادی در پرونده ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  for (const control of [filter, period]) control.addEventListener("change", () => busy(null, () => load(1)));
  await load(1);
}
