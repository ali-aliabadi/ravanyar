import { api, busy, confirmAction, faDateTime, h } from "./lib.js";
import { SHOW_POST_MVP } from "./mvp.js";

const PAGE_SIZE = 20;
const KINDS = {
  journal: "یادداشت ژورنال", journal_voice: "ضبط صوتی ژورنال", referral: "ارجاع تخصصی", referral_goals: "هدف‌های ارجاع",
  written_opinion: "نظر دوم برای درمانگر فرستنده", session_rating: "امتیاز جلسه",
};

export async function renderRecordSharing(view) {
  const list = h("section", { class: "card stack", "aria-live": "polite", tabindex: -1 });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "اشتراک‌های فعال پرونده"),
    h("p", {}, "دسترسی‌هایی را که جداگانه برای درمانگران فعال کرده‌اید، اینجا بررسی و مدیریت کنید."),
    h("a", { class: "btn ghost small", href: "#record" }, "بازگشت به پرونده")), list);
  let latest = 0;

  function control(item, page) {
    const id = encodeURIComponent(item.id);
    const journal = ["journal", "journal_voice"].includes(item.kind);
    if (SHOW_POST_MVP && !journal) {
      if (item.kind === "session_rating") return h("a", { class: "btn ghost small",
        href: `#bookings/feedback-share/${id}` }, "مدیریت اشتراک امتیاز");
      return h("a", { class: "btn ghost small", href: `#referrals/${id}` }, "مدیریت ارجاع");
    }
    // Existing grants must remain revocable even when their feature is hidden.
    const path = journal ? `/me/journal/${encodeURIComponent(item.resource_id)}/share/${id}` : {
      referral: `/me/referrals/${id}/consent`,
      referral_goals: `/me/referrals/${id}/goals`,
      written_opinion: `/me/referrals/${id}/written-opinion/share`,
      session_rating: `/me/bookings/${id}/feedback/share`,
    }[item.kind];
    const label = journal ? "پس گرفتن دسترسی ژورنال" : "پس گرفتن دسترسی";
    const message = {
      referral: "این ارجاع بسته می‌شود و خلاصه، هدف‌های مشترک و پرسش و پاسخ نظر دوم از ارجاع پاک می‌شوند.",
      session_rating: "دسترسی درمانگر به امتیاز قطع می‌شود و پاسخ او پاک می‌شود.",
    }[item.kind] ?? `دسترسی درمانگر به «${KINDS[item.kind]}» قطع می‌شود.`;
    const button = h("button", { type: "button", class: "btn ghost small" }, label);
    button.addEventListener("click", async () => {
      const confirmed = await confirmAction(label, message, label);
      if (!confirmed || !button.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", path);
        if (list.isConnected) {
          await load(page);
          if (list.isConnected) (list.querySelector("a,button") ?? list).focus();
        }
      });
    });
    return button;
  }

  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `/me/record/sharing?page=${page}`);
    if (!list.isConnected || request !== latest) return;
    if (page > 1 && (page - 1) * PAGE_SIZE >= count) return load(page - 1);
    const rows = items.map((item) => h("li", {}, h("div", { class: "meta" },
      h("strong", { dir: "auto" }, item.recipient),
      h("small", {}, KINDS[item.kind]),
      item.given_at && h("small", {}, "اشتراک از ", h("time", { datetime: item.given_at }, faDateTime(item.given_at))),
      item.expires_at && h("small", {}, "تا ", h("time", { datetime: item.expires_at }, faDateTime(item.expires_at)))),
    control(item, page)));
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "اشتراک فعالی در پرونده ندارید."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  await load(1);
}
