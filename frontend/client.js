// Client screens. SPEC-0004: find an approved therapist and read their public profile.
// SPEC-0004: book one of their free times, and see or cancel your bookings.
// The search text says what someone needs help with: it stays in memory, never in the URL.
import {
  SPECIALTIES, api, busy, byDay, chip, confirmAction, download, fa, faDay, faTime, h, specialtyNames, toast, toman,
} from "./lib.js";
import { callOpen, renderCall } from "./call.js";
import { renderTechnicalReport, technicalReportLink } from "./appointment-support.js";
import { refundReceiptLink, renderPaymentReceipts, renderPendingPayments } from "./payment-receipts.js";
import { renderCheckoutResult, startAppointmentCheckout } from "./appointment-checkout.js";
import { renderSessionAttendance } from "./session-attendance.js";
import { renderSessionConsentReceipts, sessionConsentReceiptLink } from "./session-consent-receipts.js";
import { accessHistoryPanel } from "./record-access.js";
import { recordProfilePanel } from "./record-profile.js";
import { renderRecordTimeline } from "./record-timeline.js";
import { renderRecordSharing } from "./record-sharing.js";
import { careGoalsPanel } from "./care-goals.js";
import { renderClientAssessments } from "./assessment-results.js";
import { renderFeedbackShare, renderSessionFeedback } from "./session-feedback.js";
import { sessionThemesPanel } from "./session-themes.js";
import { SHOW_POST_MVP } from "./mvp.js";

const PAGE_SIZE = 20; // the API's page size (api_search.py)
let query = "";
let specialty = "";
let availableSoon = false;
let flash = ""; // shown once on the bookings tab after booking or moving
const when = (iso) => `${faDay(iso)}، ساعت ${faTime(iso)}`;

export function clearDirectorySearch() {
  query = "";
  specialty = "";
  availableSoon = false;
}

const facts = (p) => h("dl", { class: "rows" },
  h("div", {}, h("dt", {}, "عنوان"), h("dd", {}, p.title)),
  p.experience_years != null && h("div", {}, h("dt", {}, "سابقهٔ حرفه‌ای"),
    h("dd", {}, `${fa(p.experience_years)} سال`)),
  p.specialties.length > 0 && h("div", {}, h("dt", {}, "تخصص"), h("dd", {}, specialtyNames(p.specialties))),
  h("div", {}, h("dt", {}, "هزینهٔ هر جلسه"), h("dd", {}, p.fee_rial ? toman(p.fee_rial) : "—")));

const card = (p) => h("article", { class: "card profile-card" },
  h("div", { class: "profile-identity" },
    h("span", { class: "profile-monogram", "aria-hidden": "true" },
      p.display_name.trim().replace(/^دکتر\s+/, "").charAt(0) || "ر"),
    h("div", {}, h("h2", {}, p.display_name), h("p", { class: "muted" }, p.title))),
  p.specialties.length > 0 && h("p", { class: "profile-specialties" },
    p.specialties.map((code) => chip(SPECIALTIES[code] || code))),
  h("div", { class: "profile-card-footer" },
    h("div", {}, h("small", {}, "هزینهٔ هر جلسه"),
      h("strong", {}, p.fee_rial ? toman(p.fee_rial) : "—")),
    h("a", { class: "btn ghost small", href: `#find/${encodeURIComponent(p.id)}`,
      "aria-label": `مشاهدهٔ پروفایل ${p.display_name}` }, "مشاهدهٔ پروفایل",
      h("span", { class: "icon icon-arrow", "aria-hidden": "true" }))));

// `moving`: the id of the client's booking being moved to one of these times, or "".
async function pickSlot(button, p, slot, moving, view, ctx) {
  const demo = !moving && (ctx.mockStaging || (ctx.me.demo_appointment_checkout && p.fee_rial > 0));
  const book = async () => {
    await api("POST", moving ? `/bookings/${moving}/move` : "/bookings", { slot_id: slot.id });
    flash = moving ? "جلسه جابه‌جا شد." : demo
      ? "جلسهٔ آزمایشی رزرو شد. مبلغی دریافت نشد." : "جلسه رزرو شد.";
    location.hash = "bookings";
  };
  if (!moving && (ctx.paymentLive || ctx.paymentSandbox)) return startAppointmentCheckout(button, p, slot, ctx.paymentLive);
  if (demo) return renderMockCheckout(view, p, slot, ctx.rerender, book);
  const [title, verb] = moving ? ["جابه‌جایی جلسه", "جابه‌جایی"] : ["رزرو جلسه", "رزرو"];
  if (!await confirmAction(title, `جلسه با ${p.display_name}، ${when(slot.start_at)}؟`, verb)) return;
  await busy(button, book);
}

function renderMockCheckout(view, profile, slot, goBack, book) {
  const title = h("h1", { id: "checkout-title", tabindex: -1 }, "رزرو آزمایشی جلسه");
  const back = h("button", { class: "btn ghost", type: "button", onclick: goBack }, "بازگشت به زمان‌ها");
  const pay = h("button", {
    class: "btn primary", type: "button", onclick: async () => {
      back.disabled = true;
      try { await busy(pay, book); }
      finally { back.disabled = false; }
    },
  }, "تأیید و رزرو آزمایشی");
  view.replaceChildren(h("section", { class: "mock-checkout", "aria-labelledby": title.id },
    h("header", { class: "mock-checkout-head" },
      title),
    h("div", { class: "mock-checkout-body stack" },
      h("dl", { class: "rows" },
        h("div", {}, h("dt", {}, "جلسه"), h("dd", {}, profile.display_name)),
        h("div", {}, h("dt", {}, "زمان به وقت تهران"), h("dd", {}, when(slot.start_at))),
        h("div", {}, h("dt", {}, "مبلغ نمایشی"), h("dd", {}, toman(profile.fee_rial ?? 0)))),
      h("p", { class: "mock-checkout-note" }, "برای این رزرو مبلغی دریافت نمی‌شود."),
      h("div", { class: "mock-checkout-actions" }, pay, back))));
  title.focus();
}

async function renderProfile(view, id, moving, ctx) {
  const path = `/therapists/${encodeURIComponent(id)}`;
  const [p, slots] = await Promise.all([api("GET", path), api("GET", `${path}/slots`)]);
  const days = [...byDay(slots)].map(([, list]) => h("div", { class: "stack" },
    h("h3", {}, faDay(list[0].start_at)),
    h("div", { class: "row" }, list.map((s) => h("button", {
      class: "btn ghost small", onclick: (e) => pickSlot(e.currentTarget, p, s, moving, view, ctx),
    }, faTime(s.start_at))))));
  view.replaceChildren(
    h("div", { class: "hero stack" },
      h("a", { class: "link back-link", href: "#find" }, "بازگشت به نتایج"),
      h("h1", {}, p.display_name)),
    h("div", { class: "card stack" }, facts(p), p.bio && h("p", {}, p.bio)),
    h("div", { class: "card" }, h("h2", {}, moving ? "زمان جدید جلسه را انتخاب کنید" : "زمان‌های آزاد"),
      h("p", { class: "muted" }, "ساعت‌ها به وقت تهران است. هر جلسه ۵۰ دقیقه است."),
      ...(days.length ? days : [h("p", { class: "muted" }, "فعلاً زمان آزادی اعلام نشده است.")])),
  );
}

const STATUS = { booked: ["رزرو شده", "ok"], cancelled: ["لغو شده", "off"], moved: ["جابه‌جا شده", ""] };
const BY = { client: "توسط شما", therapist: "توسط درمانگر", system: "" };
const RECENT_CHANGE_MS = 7 * 24 * 60 * 60_000;

function recentBookingChanges(rows, now) {
  const changes = rows.filter((b) => {
    const changed = Date.parse(b.changed_at);
    return (b.status === "cancelled" || b.status === "moved") && changed <= now && changed >= now - RECENT_CHANGE_MS;
  })
    .sort((left, right) => Date.parse(right.changed_at) - Date.parse(left.changed_at));
  if (!changes.length) return null;
  return h("section", { class: "card" }, h("h2", {}, "تغییرهای اخیر نوبت‌ها"),
    h("ul", { class: "docs" }, changes.map((b) => {
      const action = b.status === "moved" ? "جابه‌جا شده" : `لغو شده ${BY[b.cancelled_by] ?? ""}`.trim();
      return bookingRow(b, h("div", { class: "meta" }, chip(action, b.status === "cancelled" ? "off" : ""),
        h("small", { class: "muted" }, "زمان تغییر ", h("time", { datetime: b.changed_at }, when(b.changed_at)))),
        refundReceiptLink(b.refund_receipt_id));
    })));
}

// SPEC-0004: an optional first name, shown only to a therapist the client is booked with.
function nameCard(me) {
  const input = h("input", { type: "text", name: "name", maxlength: 40, value: me.name, class: "grow",
    "aria-label": "نام کوچک" });
  const form = h("form", { class: "row" }, input, h("button", { class: "btn ghost", type: "submit" }, "ذخیره"));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    busy(e.submitter, async () => {
      await api("PUT", "/me/name", { name: input.value.trim() });
      toast("ذخیره شد.", true);
    });
  });
  return h("div", { class: "card" }, h("h2", {}, "نامی که درمانگر می‌بیند"),
    h("p", { class: "muted" }, "اختیاری. فقط درمانگری که با او جلسه دارید آن را می‌بیند و هر بار دیدنش ثبت می‌شود."),
    form);
}

const confirmedSummary = (note, bookingId) => h("div", { class: "note stack" },
  h("strong", {}, "خلاصهٔ جلسه"), h("p", {}, note.summary),
  note.demo && h("p", { class: "muted" }, "این خلاصه نمونه‌ای ساختگی برای نمایش است."),
  note.follow_up && h("div", {}, h("strong", {}, "پیگیری جلسهٔ بعد"),
    h("p", { class: "exercise-text", dir: "auto" }, note.follow_up)),
  note.treatment_plan && h("div", {}, h("strong", {}, "برنامهٔ درمان تأییدشده"),
    h("p", { class: "exercise-text", dir: "auto" }, note.treatment_plan)),
  sessionThemesPanel(bookingId));

// SPEC-0005: the therapist's confirmed summary, opened in place.
const summaryButton = (b) => h("button", { class: "btn ghost small", onclick: (e) => {
  const btn = e.currentTarget;
  busy(btn, async () => {
    const note = await api("GET", `/bookings/${b.id}/note`);
    btn.replaceWith(confirmedSummary(note, b.id));
  });
} }, "خلاصهٔ جلسه");

const bookingRow = (b, ...actions) => h("li", {},
  h("div", { class: "meta" }, h("span", {}, b.therapist_name || "درمانگر"), h("small", {}, when(b.start_at))),
  ...actions);

async function renderRecord(view) {
  const [, section, id] = location.hash.split("/");
  if (section === "assessments") return renderClientAssessments(view, id);
  if (section === "timeline") return renderRecordTimeline(view);
  if (section === "sharing") return renderRecordSharing(view);
  if (section === "note" && id) {
    const panel = h("section", { class: "card stack", "aria-live": "polite" });
    view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "یادداشت تأییدشده"),
      h("a", { class: "btn ghost small", href: "#record/timeline" }, "بازگشت به رویدادها")), panel);
    const note = await api("GET", `/bookings/${encodeURIComponent(id)}/note`);
    if (panel.isConnected) panel.replaceChildren(confirmedSummary(note, id));
    return;
  }
  const summaries = h("section", { class: "card" }, h("p", { role: "status" }, "در حال بارگذاری…"));
  const goals = careGoalsPanel();
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پروندهٔ من"),
    SHOW_POST_MVP && h("a", { class: "btn ghost small", href: "#record/assessments" }, "نتیجه‌های ارزیابی"),
    h("a", { class: "btn ghost small", href: "#record/sharing" }, "اشتراک‌های فعال"),
    h("a", { class: "btn ghost small", href: "#record/timeline" }, "رویدادهای پرونده")),
    recordProfilePanel(), goals, summaries, accessHistoryPanel());
  if (section === "goals") goals.open = true;
  const all = await api("GET", "/me/bookings");
  const confirmed = all.filter((b) => b.summary);
  summaries.replaceChildren(h("h2", {}, "خلاصه‌های تأییدشدهٔ جلسه‌ها"), confirmed.length
    ? h("ul", { class: "docs" }, confirmed.map((b) => bookingRow(b, summaryButton(b))))
    : h("p", { class: "muted" }, "هنوز خلاصهٔ تأییدشده‌ای ندارید."));
}

async function renderBookings(view, ctx) {
  const [, sub, bookingId, action] = location.hash.split("/"); // #bookings/call/<booking>
  if (sub === "call") return renderCall(view, bookingId, "bookings");
  if (sub === "checkout") return renderCheckoutResult(view, bookingId, action === "cancelled");
  if (sub === "receipts") return renderPaymentReceipts(view, bookingId);
  if (sub === "pending-payments") return renderPendingPayments(view, ctx);
  if (sub === "feedback" && bookingId) return renderSessionFeedback(view, bookingId);
  if (sub === "feedback-share" && bookingId) return renderFeedbackShare(view, bookingId);
  if (sub === "attendance" && bookingId) return renderSessionAttendance(view, bookingId, false);
  if (sub === "consent" && bookingId) return renderSessionConsentReceipts(view, bookingId, "bookings");
  if (sub === "support" && bookingId) return renderTechnicalReport(view, bookingId, "bookings");
  const [all, me] = await Promise.all([api("GET", "/me/bookings"), api("GET", "/me")]); // latest first
  const now = Date.now();
  // A session stays here while its call is open (SPEC-0005), not only until it starts.
  const upcoming = all.filter((b) => b.status === "booked"
    && (new Date(b.start_at) > now || callOpen(b.start_at))).reverse();
  const rest = all.filter((b) => !upcoming.includes(b));
  const cancel = (b) => h("button", { class: "btn ghost small", onclick: async (e) => {
    const btn = e.currentTarget;
    if (!await confirmAction("لغو جلسه", `جلسهٔ ${when(b.start_at)} لغو شود؟`, "لغو جلسه")) return;
    busy(btn, async () => { await api("POST", `/bookings/${b.id}/cancel`); await ctx.rerender(); toast("جلسه لغو شد.", true); });
  } }, "لغو");
  const exportCalendar = (b) => h("button", { class: "btn ghost small", type: "button",
    onclick: async (event) => {
      const button = event.currentTarget;
      const confirmed = await confirmAction("دریافت فایل تقویم",
        "فایل فقط زمان نوبت را دارد. اگر نوبت عوض شود، باید تقویم خود را دستی به‌روز کنید.", "دریافت فایل");
      if (!confirmed || !button.isConnected) return;
      await busy(button, () => download(`/me/bookings/${encodeURIComponent(b.id)}/calendar`, "appointment.ics"));
    } }, "فایل تقویم");
  view.replaceChildren(
    h("div", { class: "hero" }, h("h1", {}, "نوبت‌های من"),
      (ctx.paymentSandbox || ctx.paymentLiveVerification || me.has_sandbox_receipts || me.has_live_receipts) && h("div", { class: "row" },
        h("a", { class: "btn ghost small", href: "#bookings/receipts" },
          "رسیدهای پرداخت"),
        (ctx.paymentSandbox || ctx.paymentLiveVerification) && h("a", { class: "btn ghost small", href: "#bookings/pending-payments" },
          "پرداخت‌های در انتظار تأیید"))),
    recentBookingChanges(rest, now),
    h("div", { class: "card" }, h("h2", {}, "جلسه‌های پیش رو"),
      upcoming.length ? h("ul", { class: "docs" }, upcoming.map((b) => bookingRow(b,
        h("div", { class: "row" },
          callOpen(b.start_at) && h("button", { class: "btn primary small",
            onclick: () => { location.hash = `bookings/call/${b.id}`; } }, "ورود به جلسه"),
          !callOpen(b.start_at) && h("a", { class: "btn ghost small",
            href: `#bookings/call/${encodeURIComponent(b.id)}` }, "تست دوربین و میکروفون"),
          callOpen(b.start_at) && technicalReportLink(b.id, "bookings"),
          sessionConsentReceiptLink(b.id, "bookings"),
          new Date(b.start_at) > now && h("button", { class: "btn ghost small",
            onclick: () => { location.hash = `find/${b.therapist_id}/move/${b.id}`; } }, "جابه‌جایی"),
          new Date(b.start_at) > now && exportCalendar(b),
          new Date(b.start_at) > now && cancel(b)))))
        : h("div", { class: "stack" }, h("p", { class: "muted" }, "جلسهٔ رزرو شده‌ای ندارید."),
          h("button", { class: "btn primary", onclick: () => { location.hash = "find"; } }, "یافتن درمانگر"))),
    ...(rest.length ? [h("div", { class: "card" }, h("h2", {}, "گذشته و لغو شده"),
      h("ul", { class: "docs" }, rest.map((b) => bookingRow(b,
        b.summary ? summaryButton(b)
          : chip(`${STATUS[b.status][0]} ${b.status === "cancelled" ? BY[b.cancelled_by] || "" : ""}`.trim(),
            STATUS[b.status][1]),
        SHOW_POST_MVP && b.feedback_available && h("a", { class: "btn ghost small",
          href: `#bookings/feedback/${encodeURIComponent(b.id)}` }, "ارزیابی جلسه"),
        b.status === "booked" && h("a", { class: "btn ghost small",
          href: `#bookings/attendance/${encodeURIComponent(b.id)}` }, "وضعیت برگزاری"),
        (b.status === "booked" || b.changed_at) && technicalReportLink(b.id, "bookings"),
        sessionConsentReceiptLink(b.id, "bookings"),
        refundReceiptLink(b.refund_receipt_id),
        b.status === "booked" && b.therapist_name && h("a", {
          class: "btn ghost small", href: `#find/${encodeURIComponent(b.therapist_id)}`,
        }, "رزرو دوباره")))))] : []),
    nameCard(me),
  );
  if (flash) { toast(flash, true); flash = ""; }
}

async function renderSearch(view, ctx) {
  const [, id, mode, moving] = location.hash.split("/"); // #find/<therapist>[/move/<booking>]
  if (id) return renderProfile(view, id, mode === "move" ? moving : "", ctx);

  let page = 1;
  let latest = 0;
  const results = h("div", { class: "directory-grid" });
  const summary = h("p", { class: "directory-summary", role: "status" }, "در حال جست‌وجو…");
  const more = h("button", { class: "btn ghost block", type: "button", hidden: true }, "نتایج بیشتر");
  async function load(reset) {
    const request = ++latest;
    const nextPage = reset ? 1 : page + 1;
    if (reset) more.hidden = true;
    const data = await api("POST", `/therapists/search?page=${nextPage}`, {
      q: query, specialty: specialty || null, available_soon: availableSoon,
    });
    if (request !== latest || !results.isConnected) return;
    page = nextPage;
    const cards = data.items.map(card);
    if (!reset) results.append(...cards);
    else results.replaceChildren(...(cards.length ? cards : [
      h("div", { class: "card view-state directory-empty" },
        h("h2", {}, "درمانگری پیدا نشد"),
        h("p", { class: "muted" }, availableSoon
          ? "برای دیدن درمانگرانی با زمان‌های دیرتر، فیلتر زمان آزاد را بردارید."
          : query || specialty
          ? "جست‌وجو را با نام یا تخصص دیگری امتحان کنید." : "در حال حاضر درمانگری در فهرست نیست."),
        (query || specialty || availableSoon) && h("button", { class: "btn ghost small", type: "button",
          onclick: (e) => busy(e.currentTarget, async () => {
            input.value = query = "";
            pick.value = specialty = "";
            availability.checked = availableSoon = false;
            await load(true);
            input.focus({ preventScroll: true });
          }) }, "پاک کردن فیلترها")),
    ]));
    summary.textContent = `${fa(data.count)} درمانگر`;
    more.hidden = page * PAGE_SIZE >= data.count;
  }
  more.addEventListener("click", (e) => busy(e.currentTarget, () => load(false)));

  const input = h("input", {
    type: "search", name: "q", maxlength: 100, value: query,
    placeholder: "نام یا عنوان درمانگر", "aria-label": "جست‌وجوی درمانگر",
  });
  const pick = h("select", { name: "specialty", "aria-label": "تخصص" },
    h("option", { value: "" }, "همهٔ تخصص‌ها"),
    Object.entries(SPECIALTIES).map(([v, t]) => h("option", { value: v, selected: v === specialty }, t)));
  const availability = h("input", { type: "checkbox", name: "available_soon", checked: availableSoon });
  const form = h("form", { class: "directory-search", role: "search" }, input, pick,
    h("button", { class: "btn primary", type: "submit" },
      h("span", { class: "icon icon-search", "aria-hidden": "true" }), "جست‌وجو"),
    h("label", { class: "directory-availability" }, availability, "زمان آزاد در ۷ روز آینده"));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    query = input.value.trim();
    specialty = pick.value;
    availableSoon = availability.checked;
    busy(e.submitter, () => load(true));
  });

  view.replaceChildren(
    h("div", { class: "hero directory-hero" }, h("h1", {}, "درمانگر خود را پیدا کنید"),
      h("p", { class: "muted" }, "از میان درمانگران با مدارک تأییدشده، بر اساس نام یا تخصص جست‌وجو کنید."),
      form),
    summary, results, more,
  );
  await load(true);
}

export const tabs = [
  { id: "find", label: "یافتن درمانگر", render: renderSearch },
  { id: "bookings", label: "نوبت‌های من", render: renderBookings },
  { id: "record", label: "پروندهٔ من", render: renderRecord },
];
