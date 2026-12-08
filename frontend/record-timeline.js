import { api, busy, faDateTime, h } from "./lib.js";

const PAGE_SIZE = 20;
const referralLink = (event) => `#referrals/${encodeURIComponent(event.entry_id)}`;
const SECTIONS = {
  session_note: ["تأیید خلاصهٔ جلسه", (event) => `#record/note/${encodeURIComponent(event.booking_id)}`],
  assessment: ["ثبت ارزیابی", () => "#record/assessments"],
  goal: ["تعریف هدف درمان", () => "#record/goals"],
  exercise: ["تعیین تمرین", () => "#exercises"],
  referral_shared: ["شروع دسترسی ارجاع", referralLink],
  referral_ended: ["پایان دسترسی ارجاع", referralLink],
};

export async function renderRecordTimeline(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "رویدادهای پرونده"),
    h("a", { class: "btn ghost small", href: "#record" }, "بازگشت به پرونده")), panel);
  let latest = 0;

  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `/me/record/timeline?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    if (page > 1 && count <= (page - 1) * PAGE_SIZE) return load(page - 1);
    const rows = items.map((event) => {
      const [label, link] = SECTIONS[event.kind];
      return h("li", {}, h("a", { class: "link", href: link(event) }, label),
        h("time", { datetime: event.at }, faDateTime(event.at)));
    });
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز رویدادی در پرونده ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  await load(1);
}
