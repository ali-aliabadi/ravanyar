import { privateRating } from "./private-rating.js";
import { technicalReportLink } from "./appointment-support.js";
import { api, busy, chip, confirmAction, fa, faDateTime, field, h } from "./lib.js";

const CRITERIA = { punctuality: "وقت‌شناسی", booking_ease: "سهولت رزرو", communication: "ارتباط حرفه‌ای" };

export async function renderSessionFeedback(view, bookingId) {
  return privateRating(view, {
    path: `/me/bookings/${encodeURIComponent(bookingId)}/feedback`,
    title: "ارزیابی جلسه", backHref: "#bookings", backText: "بازگشت به نوبت‌ها",
    question: "تجربهٔ شما از جلسه", removeText: "امتیاز این جلسه حذف می‌شود.",
    criteria: CRITERIA, shareHref: `#bookings/feedback-share/${encodeURIComponent(bookingId)}`,
    extraAction: technicalReportLink(bookingId, "bookings"),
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
    const { ratings, revision, version, active, can_share, acknowledged_at, reply } = await api("GET", path);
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
      acknowledged_at && h("p", {}, "درمانگر دریافت امتیازها را تأیید کرد."),
      reply && h("section", {}, h("h2", {}, "پاسخ درمانگر"), h("p", { dir: "auto" }, reply)),
      h("p", { class: "muted" }, "تغییر امتیازها دسترسی قبلی را لغو می‌کند."),
      (active || can_share) && button);
  }
  await load();
}

function experienceSummary() {
  const toggle = h("summary", {}, "خلاصهٔ آزمایشی تجربهٔ جلسه‌ها");
  const body = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", { class: "card" }, toggle, body);
  let request = 0;
  panel.addEventListener("toggle", () => {
    const current = ++request;
    body.replaceChildren();
    if (!panel.open) return;
    busy(toggle, async () => {
      const result = await api("GET", "/therapist/shared-feedback/experience-summary");
      if (current !== request || !panel.isConnected) return;
      body.replaceChildren(h("p", {}, result
        ? `میانگین ${Number(result.mean).toLocaleString("fa-IR", { minimumFractionDigits: 1 })} از ۵، از ${fa(result.contributors)} مراجع آزمایشی`
        : "هنوز اشتراک‌های کافی برای نمایش خلاصه وجود ندارد."),
      h("p", { class: "muted" }, "آخرین امتیاز کلیِ به‌اشتراک‌گذاشته‌شدهٔ هر مراجع در ۹۰ روز گذشته، با دست‌کم ۵ مراجع. این امتیازها تجربهٔ گزارش‌شدهٔ جلسه را نشان می‌دهند."));
    });
  });
  return panel;
}

export async function renderSharedFeedbackInbox(view, showSummary = false) {
  const pending = h("input", { type: "checkbox", checked: true });
  const list = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "امتیازهای به‌اشتراک‌گذاشته‌شده"),
    h("a", { class: "btn ghost small", href: "#notes" }, "بازگشت به خلاصه‌ها")),
    showSummary && experienceSummary(),
    h("div", { class: "checks" }, h("label", {}, pending, "فقط در انتظار تأیید دریافت")), list);
  let latest = 0;

  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `/therapist/shared-feedback?page=${page}&pending_only=${pending.checked}`);
    if (!list.isConnected || request !== latest) return;
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" },
        h("time", { datetime: item.appointment_at }, faDateTime(item.appointment_at)),
        item.acknowledged_at ? chip("دریافت ثبت شده", "ok") : chip("در انتظار تأیید دریافت", "warn")),
      h("a", { class: "btn ghost small", href: `#notes/shared-feedback/${encodeURIComponent(item.booking_id)}` }, "دیدن امتیاز")));
    const go = (target, title) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, title);
    list.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "امتیازی در این فهرست نیست."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * 20 < count && go(page + 1, "صفحهٔ بعد")));
  }
  pending.addEventListener("change", () => {
    list.replaceChildren();
    busy(pending, () => load(1));
  });
  await load(1);
}

export async function renderSharedFeedback(view, bookingId, fromInbox = false) {
  const path = `/therapist/bookings/${encodeURIComponent(bookingId)}/shared-feedback`;
  const panel = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "امتیاز به‌اشتراک‌گذاشته‌شده"),
    h("a", { class: "btn ghost small", href: fromInbox ? "#notes/shared-feedback" : "#notes" },
      fromInbox ? "بازگشت به امتیازهای مشترک" : "بازگشت به خلاصه‌ها")), panel);
  async function load() {
    try {
      const ratings = await api("GET", path);
      if (!panel.isConnected) return;
      const acknowledge = h("button", { class: "btn ghost small", type: "button",
        onclick: (event) => busy(event.currentTarget, async () => {
          await api("PUT", `${path}/acknowledge`, { grant_revision: ratings.grant_revision });
          if (panel.isConnected) await load();
        }) }, "تأیید دریافت");
      const reply = h("textarea", { required: true, maxlength: 1200, rows: 4, dir: "auto" });
      reply.value = ratings.reply ?? "";
      async function publish(value) {
        await api("PUT", `${path}/reply`, { grant_revision: ratings.grant_revision, reply: value });
        if (panel.isConnected) await load();
      }
      const submit = h("button", { class: "btn primary small", type: "submit" }, "ارسال پاسخ");
      const remove = ratings.reply && h("button", { class: "btn ghost small", type: "button",
        onclick: async (event) => {
          const button = event.currentTarget;
          if (!await confirmAction("حذف پاسخ", "پاسخ از صفحهٔ بازخورد مراجع حذف می‌شود.", "حذف پاسخ")
            || !button.isConnected) return;
          await busy(button, () => publish(null));
        } }, "حذف پاسخ");
      const form = h("form", { class: "stack" },
        field("پاسخ خصوصی برای مراجع", reply, "پاسخ در صفحهٔ اشتراک امتیاز همین مراجع نمایش داده می‌شود."),
        h("div", { class: "row" }, submit, remove));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        busy(submit, () => publish(reply.value.trim()));
      });
      panel.replaceChildren(scoreList(ratings),
        ratings.acknowledged_at ? h("p", {}, "دریافت ثبت شد.") : acknowledge, form);
    } catch (error) {
      if (error.status !== 404) throw error;
      if (panel.isConnected) panel.replaceChildren(h("p", {}, "امتیازی برای این نوبت به اشتراک گذاشته نشده است."));
    }
  }
  await load();
}
