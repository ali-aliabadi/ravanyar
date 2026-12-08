import { privateRating } from "./private-rating.js";
import { api, busy, confirmAction, fa, h } from "./lib.js";

const CRITERIA = { punctuality: "وقت‌شناسی", booking_ease: "سهولت رزرو", communication: "ارتباط حرفه‌ای" };

export async function renderSessionFeedback(view, bookingId) {
  return privateRating(view, {
    path: `/me/bookings/${encodeURIComponent(bookingId)}/feedback`,
    title: "ارزیابی جلسه", backHref: "#bookings", backText: "بازگشت به نوبت‌ها",
    question: "تجربهٔ شما از جلسه", removeText: "امتیاز این جلسه حذف می‌شود.",
    criteria: CRITERIA, shareHref: `#bookings/feedback-share/${encodeURIComponent(bookingId)}`,
  });
}

function scoreList(ratings) {
  return h("dl", { class: "rows" }, Object.entries({ score: "امتیاز کلی", ...CRITERIA })
    .filter(([key]) => ratings[key] != null)
    .map(([key, label]) => h("div", {}, h("dt", {}, label), h("dd", {}, `${fa(ratings[key])} از ۵`))));
}

export async function renderFeedbackShare(view, bookingId) {
  const id = encodeURIComponent(bookingId);
  const path = `/me/bookings/${id}/feedback/share`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "اشتراک امتیاز جلسه"),
    h("a", { class: "btn ghost small", href: `#bookings/feedback/${id}` }, "بازگشت به ارزیابی")), panel);
  async function load() {
    const { ratings, revision, version, active, can_share } = await api("GET", path);
    if (!panel.isConnected) return;
    if (!revision) {
      panel.replaceChildren(h("p", {}, "برای اشتراک، ابتدا امتیاز جلسه را ذخیره کنید."));
      return;
    }
    const button = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
      if (!active && !await confirmAction("اشتراک امتیاز",
        "درمانگر این امتیازها را همراه با نوبت مربوط به آن‌ها می‌بیند.", "اشتراک با درمانگر")) return;
      if (!button.isConnected) return;
      await busy(button, async () => {
        if (active) await api("DELETE", path);
        else await api("PUT", path, { revision, version });
        if (panel.isConnected) await load();
      });
    } }, active ? "لغو اشتراک" : "اشتراک با درمانگر");
    panel.replaceChildren(scoreList(ratings),
      h("p", {}, active ? "درمانگر این جلسه به امتیازها دسترسی دارد." : "امتیازها در حساب شما خصوصی هستند."),
      h("p", { class: "muted" }, "تغییر امتیازها دسترسی قبلی را لغو می‌کند."),
      (active || can_share) && button);
  }
  await load();
}

export async function renderSharedFeedback(view, bookingId) {
  const panel = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "امتیاز به‌اشتراک‌گذاشته‌شده"),
    h("a", { class: "btn ghost small", href: "#notes" }, "بازگشت به خلاصه‌ها")), panel);
  try {
    const ratings = await api("GET", `/therapist/bookings/${encodeURIComponent(bookingId)}/shared-feedback`);
    if (panel.isConnected) panel.replaceChildren(scoreList(ratings));
  } catch (error) {
    if (error.status !== 404) throw error;
    if (panel.isConnected) panel.replaceChildren(h("p", {}, "امتیازی برای این نوبت به اشتراک گذاشته نشده است."));
  }
}
