// Therapist screens. SPEC-0003: profile, credential upload, submit for review.
// SPEC-0004: publish free times and see which are booked (never by whom).
// SPEC-0005: join a session's call; review, edit and confirm AI summary drafts.
import {
  MAX_SPECIALTIES, SPECIALTIES, api, busy, byDay, chip, confirmAction, download, fa, faDate, faDateTime, faDay,
  faTime, field, h, tehranDay, tehranIso, toast,
} from "./lib.js";
import { callOpen, renderCall } from "./call.js";
import { renderTechnicalReport, technicalReportLink } from "./appointment-support.js";
import { careGoalsPanel } from "./care-goals.js";
import { previousFollowUpPanel } from "./session-preparation.js";
import { recurringThemesPanel, sessionThemesPanel } from "./session-themes.js";
import { renderAssessmentEditor } from "./assessment-results.js";
import { mentoringSettings } from "./academic-mentors.js";
import { SHOW_POST_MVP } from "./mvp.js";
import { renderSessionAttendance } from "./session-attendance.js";
import { renderSessionConsentReceipts, sessionConsentReceiptLink } from "./session-consent-receipts.js";
import { renderSharedFeedback, renderSharedFeedbackInbox } from "./session-feedback.js";

export const STATUS = {
  draft: ["پیش‌نویس", ""],
  submitted: ["در انتظار بررسی", "warn"],
  approved: ["فعال", "ok"],
  rejected: ["نیاز به اصلاح", "off"],
};
export const KINDS = { license: "پروانهٔ نظام روان‌شناسی", degree: "مدرک تحصیلی", national_id: "کارت ملی" };
export const REASONS = {
  unreadable: "تصویر مدارک خوانا نیست.",
  license_invalid: "پروانه معتبر نیست یا منقضی شده است.",
  mismatch: "اطلاعات پروفایل با مدارک یکسان نیست.",
  incomplete: "مدارک یا اطلاعات کامل نیست.",
};
const STEPS = ["ثبت‌نام", "ارسال مدارک", "بررسی ناظر", "فعال‌سازی پروفایل"];
const STEP_OF = { draft: 1, rejected: 1, submitted: 2, approved: 4 };
const REVIEW_REQUIREMENTS = {
  display_name: "ذخیرهٔ نام نمایشی",
  title: "ذخیرهٔ عنوان حرفه‌ای",
  fee: "ذخیرهٔ هزینهٔ هر جلسه",
  license: "بارگذاری پروانهٔ نظام روان‌شناسی",
};

function steps(status) {
  const at = STEP_OF[status];
  return h("ol", { class: "steps" }, STEPS.map((s, i) =>
    h("li", { class: i < at ? "done" : i === at ? "now" : "" }, s)));
}

async function renderProfile(view, ctx) {
  const p = await api("GET", "/therapist/profile");
  const editable = p.status !== "submitted";
  const docsEditable = p.status === "draft" || p.status === "rejected";
  const [label, kind] = STATUS[p.status];

  const input = (name, attrs = {}) => h("input", {
    type: "text", name, value: p[name] ?? "", disabled: !editable, ...attrs,
  });
  const form = h("form", { novalidate: true },
    field("نام نمایشی", input("display_name", { maxlength: 80, required: true })),
    field("عنوان حرفه‌ای", input("title", { maxlength: 80, placeholder: "مثلاً روان‌شناس بالینی" })),
    field("سال‌های کامل سابقهٔ حرفه‌ای", input("experience_years", {
      type: "number", min: 0, max: 80, step: 1, dir: "ltr",
    }), "اختیاری است و پس از بررسی در پروفایل نمایش داده می‌شود."),
    h("fieldset", { class: "field" }, h("legend", {}, "حوزه‌های تخصصی"),
      h("div", { class: "checks" }, Object.entries(SPECIALTIES).map(([code, label]) => h("label", {},
        h("input", { type: "checkbox", name: "specialties", value: code, disabled: !editable,
          checked: p.specialties.includes(code) }), h("span", {}, label)))),
      h("small", { class: "muted" }, `حداکثر ${fa(MAX_SPECIALTIES)} مورد.`)),
    field("معرفی", h("textarea", { name: "bio", maxlength: 2000, disabled: !editable }, p.bio)),
    field("هزینهٔ هر جلسه (تومان)", input("fee", {
      type: "number", min: 1000, step: 1000, dir: "ltr",
      value: p.fee_rial ? p.fee_rial / 10 : "",
    })),
    editable && h("button", { class: "btn primary", type: "submit" }, "ذخیره"),
  );
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const d = new FormData(form);
    const specialties = d.getAll("specialties");
    if (specialties.length > MAX_SPECIALTIES) return toast(`حداکثر ${fa(MAX_SPECIALTIES)} تخصص انتخاب کنید.`);
    busy(e.submitter, async () => {
      const fee = Number(d.get("fee"));
      const years = d.get("experience_years");
      await api("PUT", "/therapist/profile", {
        display_name: d.get("display_name").trim(),
        title: d.get("title").trim(),
        bio: d.get("bio").trim(),
        experience_years: years === "" ? null : Number(years),
        specialties,
        fee_rial: fee ? fee * 10 : null,
      });
      await ctx.rerender();
      toast(p.status === "approved" ? "ذخیره شد. تغییر اطلاعات حرفه‌ای دوباره بررسی می‌شود." : "ذخیره شد.", true);
    });
  });

  const docs = h("ul", { class: "docs" }, p.credentials.map((c) => h("li", {},
    h("div", { class: "meta" },
      h("button", { class: "link", type: "button",
        onclick: (e) => busy(e.currentTarget, () => download(`/credentials/${c.id}`, KINDS[c.kind])) },
      KINDS[c.kind]),
      h("small", {}, `بارگذاری ${faDate(c.uploaded_at)}`)),
    docsEditable && h("button", { class: "btn ghost small", onclick: async (e) => {
      const btn = e.currentTarget;
      if (!await confirmAction("حذف مدرک", "این فایل حذف شود؟", "حذف")) return;
      busy(btn, async () => { await api("DELETE", `/therapist/credentials/${c.id}`); await ctx.rerender(); });
    } }, "حذف"))));

  const upload = h("form", { class: "row" },
    h("select", { name: "kind", "aria-label": "نوع مدرک" },
      Object.entries(KINDS).map(([v, t]) => h("option", { value: v }, t))),
    h("input", { type: "file", name: "file", accept: "application/pdf,image/jpeg,image/png", required: true, class: "grow" }),
    h("button", { class: "btn ghost", type: "submit" }, "بارگذاری"));
  upload.addEventListener("submit", (e) => {
    e.preventDefault();
    const file = upload.file.files[0];
    if (!file) return toast("فایلی انتخاب نشده است.");
    if (file.size > 5 * 1024 * 1024) return toast("حداکثر حجم فایل ۵ مگابایت است.");
    busy(e.submitter, async () => {
      await api("POST", "/therapist/credentials", new FormData(upload));
      await ctx.rerender();
    });
  });

  const missing = p.missing_for_review;
  const reviewStatus = h("p", { class: "muted", id: "review-readiness", role: "status" });
  const formValues = () => new URLSearchParams(new FormData(form)).toString();
  const savedValues = formValues();
  const submit = h("button", { class: "btn primary", type: "button", "aria-describedby": reviewStatus.id,
    onclick: async (event) => {
      await busy(event.currentTarget, async () => {
        try {
          await api("POST", "/therapist/submit");
        } catch (error) {
          if (![409, 422].includes(error.status) || !review.isConnected) throw error;
          await ctx.rerender();
          return toast("وضعیت پروفایل تغییر کرده است. موارد لازم را دوباره بررسی کنید.");
        }
        if (!review.isConnected) return;
        await ctx.rerender();
        toast("برای بررسی ارسال شد.", true);
      });
      if (review.isConnected) updateReadiness();
    } }, "ارسال برای بررسی");
  const review = h("section", { class: "card stack", "aria-label": "آمادگی برای بررسی" },
    h("h2", {}, "آمادگی برای بررسی"), reviewStatus,
    Boolean(missing?.length) && h("ul", { class: "docs" }, missing.map((key) => h("li", {}, REVIEW_REQUIREMENTS[key]))),
    h("div", {}, submit));
  function updateReadiness() {
    const unsaved = formValues() !== savedValues;
    submit.disabled = !missing || Boolean(missing.length || unsaved || submit.hasAttribute("aria-busy"));
    reviewStatus.textContent = !missing ? "وضعیت آمادگی بارگذاری نشد. صفحه را دوباره بارگذاری کنید."
      : unsaved ? "ابتدا تغییرات پروفایل را ذخیره کنید."
        : missing.length ? "برای ارسال پروفایل، موارد زیر را تکمیل کنید." : "پروفایل و پروانه آمادهٔ ارسال هستند.";
  }
  for (const event of ["input", "change"]) form.addEventListener(event, updateReadiness);
  updateReadiness();

  view.replaceChildren(
    h("div", { class: "hero" }, h("h1", {}, "پروفایل حرفه‌ای"),
      h("p", { class: "muted" }, p.status === "approved"
        ? "پروفایل شما فعال است و مراجعان آن را در جست‌وجو می‌بینند."
        : "پس از تأیید مدارک، پروفایل شما برای مراجعان نمایش داده می‌شود.")),
    h("div", { class: "card" },
      h("div", { class: "row" }, h("h2", { class: "grow" }, "وضعیت"), chip(label, kind)),
      steps(p.status),
      p.status === "rejected" && h("p", { class: "toast" }, REASONS[p.reject_reason] || REASONS.incomplete)),
    h("div", { class: "card" }, h("h2", {}, "اطلاعات پروفایل"), form),
    ...(SHOW_POST_MVP ? [mentoringSettings(p.status === "approved")] : []),
    h("div", { class: "card" }, h("h2", {}, "مدارک"),
      h("p", { class: "muted" }, "فایل‌ها پیش از ذخیره با کلید مخصوص شما رمزنگاری می‌شوند و فقط ناظر آن‌ها را می‌بیند. پروانه الزامی است."),
      docs, docsEditable && upload),
    docsEditable && review,
  );
}

// SPEC-0004. A Jalali week picker built from fa-IR formatting: <input type="date"> would be
// Gregorian, and a calendar library would be a dependency (ADR 0006).
const DAY_MS = 86_400_000;
const LAST_WEEK = 8; // the API refuses slots more than 60 days ahead
const HOURS = Array.from({ length: 36 }, (_, i) => {
  const minutes = 6 * 60 + i * 30; // 06:00 .. 23:30
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${minutes % 60 ? "30" : "00"}`;
});
const SLOT_STATE = { open: ["آزاد", ""], booked: ["رزرو شده", "ok"], cancelled: ["لغو شده", "off"] };
let week = 0;
let pickedDay = "";
let pickedTime = "17:00";
let pickedWeeks = 1;
const WEEKS = { 1: "فقط همین روز", 2: "۲ هفته", 4: "۴ هفته", 8: "۸ هفته" };

function slotItem(s, ctx) {
  const [label, kind] = SLOT_STATE[s.state];
  const act = (title, text, yes, method, path, done) => h("button", { class: "btn ghost small", onclick: async (e) => {
    const btn = e.currentTarget;
    if (!await confirmAction(title, text, yes)) return;
    busy(btn, async () => { await api(method, path); await ctx.rerender(); toast(done, true); });
  } }, yes);
  const future = new Date(s.start_at) > Date.now();
  return h("li", {},
    h("div", { class: "meta" }, h("span", {}, faTime(s.start_at)), chip(label, kind),
      s.client_name && h("small", {}, s.client_name)),
    s.state === "booked" && s.booking_id && callOpen(s.start_at) && h("button", {
      class: "btn primary small", onclick: () => { location.hash = `slots/call/${s.booking_id}`; },
    }, "ورود به جلسه"),
    s.state === "booked" && s.booking_id && future && !callOpen(s.start_at) && h("a", {
      class: "btn ghost small", href: `#slots/call/${encodeURIComponent(s.booking_id)}`,
    }, "تست دوربین و میکروفون"),
    s.state === "booked" && s.booking_id && callOpen(s.start_at) && technicalReportLink(s.booking_id, "slots"),
    s.state === "booked" && s.booking_id && sessionConsentReceiptLink(s.booking_id, "slots"),
    s.state === "booked" && s.booking_id && h("a", { class: "btn ghost small",
      href: `#slots/prepare/${encodeURIComponent(s.booking_id)}` }, "آمادگی برای جلسه"),
    s.state === "booked" && s.booking_id && future && h("button", { class: "btn ghost small", type: "button",
      onclick: async (event) => {
        const button = event.currentTarget;
        const confirmed = await confirmAction("یادآور تقویم",
          "فایل تقویم یک یادآور با عنوان عمومی، ۱۵ دقیقه پیش از جلسه دارد. اگر نوبت تغییر کرد، ورودی تقویم را هم به‌روزرسانی کنید.",
          "دریافت فایل");
        if (confirmed && button.isConnected) await busy(button, () =>
          download(`/therapist/bookings/${encodeURIComponent(s.booking_id)}/calendar`, "reminder.ics"));
      },
    }, "یادآور تقویم"),
    s.state === "open" && future && act("حذف زمان", "این زمان از فهرست زمان‌های آزاد حذف شود؟", "حذف",
      "DELETE", `/therapist/slots/${s.id}`, "حذف شد."),
    s.state === "booked" && future && act("لغو جلسه", "این جلسه رزرو شده است. لغو شود؟ این زمان دوباره پیشنهاد نمی‌شود.",
      "لغو جلسه", "POST", `/therapist/slots/${s.id}/cancel`, "جلسه لغو شد."));
}

async function renderSlots(view, ctx) {
  const [, sub, bookingId] = location.hash.split("/"); // #slots/call/<booking>
  if (sub === "call") return renderCall(view, bookingId, "slots");
  if (sub === "consent" && bookingId) return renderSessionConsentReceipts(view, bookingId, "slots");
  if (sub === "support" && bookingId) return renderTechnicalReport(view, bookingId, "slots");
  if (sub === "prepare" && bookingId) {
    view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "آمادگی برای جلسه"),
      h("a", { class: "btn ghost small", href: "#slots" }, "بازگشت به زمان‌ها")),
      previousFollowUpPanel(bookingId), recurringThemesPanel(bookingId), careGoalsPanel({ bookingId }));
    return;
  }
  const p = await api("GET", "/therapist/profile");
  const hero = h("div", { class: "hero" }, h("h1", {}, "زمان‌های من"),
    h("p", { class: "muted" }, "زمان‌هایی که برای جلسه آزادید. ساعت‌ها به وقت تهران و هر جلسه ۵۰ دقیقه است."));
  if (p.status !== "approved") {
    view.replaceChildren(hero, h("div", { class: "card" },
      h("p", { class: "muted" }, "پس از تأیید پروفایل می‌توانید زمان‌های آزاد خود را اعلام کنید.")));
    return;
  }
  const slots = await api("GET", "/therapist/slots");
  const days = Array.from({ length: 7 }, (_, i) => tehranDay(Date.now() + (week * 7 + i) * DAY_MS));
  if (!days.includes(pickedDay)) pickedDay = days[0];
  const go = (w) => () => { week = w; ctx.rerender(); };
  const picker = h("div", { class: "stack" },
    h("div", { class: "row" },
      h("button", { class: "btn ghost small", type: "button", disabled: week === 0, onclick: go(week - 1) }, "هفتهٔ قبل"),
      h("span", { class: "grow" }),
      h("button", { class: "btn ghost small", type: "button", disabled: week === LAST_WEEK, onclick: go(week + 1) }, "هفتهٔ بعد")),
    h("div", { class: "row", role: "group", "aria-label": "روز" }, days.map((d) => h("button", {
      type: "button", class: d === pickedDay ? "btn primary small" : "btn ghost small",
      "aria-pressed": d === pickedDay ? "true" : "false",
      onclick: () => { pickedDay = d; ctx.rerender(); },
    }, faDay(tehranIso(d, "12:00"))))));
  const time = h("select", { "aria-label": "ساعت" },
    HOURS.map((t) => h("option", { value: t, selected: t === pickedTime }, fa(t))));
  const repeat = h("select", { "aria-label": "تکرار هفتگی" },
    Object.entries(WEEKS).map(([n, t]) => h("option", { value: n, selected: Number(n) === pickedWeeks }, t)));
  const add = h("div", { class: "row" }, time, repeat, h("button", { class: "btn primary", type: "button",
    onclick: (e) => busy(e.currentTarget, async () => {
      [pickedTime, pickedWeeks] = [time.value, Number(repeat.value)];
      const start_at = tehranIso(pickedDay, pickedTime);
      let done = "زمان اضافه شد.";
      if (pickedWeeks === 1) await api("POST", "/therapist/slots", { start_at });
      else {
        const r = await api("POST", "/therapist/slots/weekly", { start_at, weeks: pickedWeeks });
        done = `${fa(r.created.length)} زمان اضافه شد.` + (r.skipped ? ` ${fa(r.skipped)} هفته با زمان دیگری هم‌پوشانی داشت یا بیش از ۶۰ روز بعد بود.` : "");
      }
      await ctx.rerender();
      toast(done, true);
    }) }, "افزودن زمان"));
  const list = [...byDay(slots)].map(([, items]) => h("div", { class: "stack" },
    h("h3", {}, faDay(items[0].start_at)), h("ul", { class: "docs" }, items.map((s) => slotItem(s, ctx)))));
  const changes = h("section", { class: "card", hidden: true });
  view.replaceChildren(hero,
    h("div", { class: "card" }, h("h2", {}, "افزودن زمان آزاد"), picker, add),
    changes,
    h("div", { class: "card" }, h("h2", {}, "زمان‌های پیش رو"),
      ...(list.length ? list : [h("p", { class: "muted" }, "هنوز زمانی اعلام نکرده‌اید.")])));
  const updates = await api("GET", "/therapist/slots/changes").catch(() => []);
  if (!changes.isConnected || !updates.length) return;
  changes.replaceChildren(h("h2", {}, "تغییرهای اخیر نوبت‌ها"),
    h("ul", { class: "docs" }, updates.map((item) => h("li", {},
      h("div", { class: "meta" }, h("time", { datetime: item.start_at }, faDateTime(item.start_at)),
        h("small", { class: "muted" }, "زمان تغییر ", h("time", { datetime: item.changed_at }, faDateTime(item.changed_at)))),
      item.status === "moved" ? chip("جابه‌جا شده") : chip("لغو شده", "off")))));
  changes.hidden = false;
}

// SPEC-0005: the AI draft is the therapist's to edit; the client sees only what they confirm.
async function openNote(item, n, ctx) {
  const path = `/bookings/${encodeURIComponent(n.booking_id)}/note`;
  const manual = n.status === "manual";
  const note = manual ? { status: "manual", summary: "", transcript: "" } : await api("GET", path);
  if (!item.isConnected) return;
  const text = h("textarea", { rows: 10, maxlength: 8000, "aria-label": "متن خلاصه" });
  text.value = note.summary;
  const followUp = h("textarea", { rows: 3, maxlength: 1200, dir: "auto" });
  followUp.value = note.follow_up ?? "";
  const quote = note.draft_follow_up;
  const copyQuote = quote && h("button", { class: "btn ghost small", type: "button", onclick: () => {
    if (followUp.value.trim()) return;
    followUp.value = quote;
    followUp.dispatchEvent(new Event("input"));
    followUp.focus();
  } }, "افزودن به موضوع پیگیری");
  if (copyQuote) followUp.addEventListener("input", () => { copyQuote.disabled = Boolean(followUp.value.trim()); });
  const plan = h("textarea", { rows: 4, maxlength: 2400, dir: "auto" });
  plan.value = note.treatment_plan ?? "";
  const save = h("button", { class: "btn primary", type: "button", onclick: (e) => busy(e.currentTarget, async () => {
    if (!text.value.trim()) return toast("متن خلاصه خالی است.");
    await api(manual ? "POST" : "PUT", manual ? `${path}/manual` : path, {
      summary: text.value.trim(), follow_up: followUp.value.trim(), treatment_plan: plan.value.trim(),
    });
    if (!item.isConnected) return;
    await ctx.rerender();
    toast("خلاصه تأیید شد و مراجع آن را می‌بیند.", true);
  }) }, note.status === "confirmed" ? "ذخیرهٔ تغییرات" : "تأیید و ارسال به مراجع");
  const discard = note.status === "drafted" && h("button", { class: "btn danger", type: "button",
    onclick: async (event) => {
      const button = event.currentTarget;
      const ok = await confirmAction("حذف پیش‌نویس", "پیش‌نویس و متن گفت‌وگو برای همیشه حذف می‌شوند.", "حذف پیش‌نویس");
      if (!ok || !item.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", path);
        if (item.isConnected) await ctx.rerender();
      });
    } }, "حذف پیش‌نویس");
  const referral = SHOW_POST_MVP && note.status === "confirmed" && !note.demo && h("a", {
    class: "btn ghost", href: `#referrals/create/${encodeURIComponent(n.booking_id)}`,
  }, "پیشنهاد ارجاع");
  item.append(h("div", { class: "note stack" },
    manual && h("p", { class: "muted" }, "با ثبت خلاصه، متن در پروندهٔ همین مراجع نمایش داده می‌شود."),
    note.demo && h("p", { class: "muted" }, "این یادداشت از یک گفت‌وگوی ساختگی برای نمایش ساخته شده است."),
    note.status === "drafted" && !note.demo && h("p", { class: "muted" },
      "این پیش‌نویسِ هوش مصنوعی است. آن را با جلسه مقایسه و اصلاح کنید؛ تا تأیید نکنید مراجع آن را نمی‌بیند."),
    text,
    copyQuote && h("div", { class: "stack" }, h("strong", {}, "پیشنهاد پیگیری از متن گفت‌وگو"),
      h("blockquote", { dir: "auto" }, quote), h("div", {}, copyQuote)),
    field("موضوع پیگیری جلسهٔ بعد (اختیاری)", followUp, "مراجع این متن را همراه خلاصهٔ تأییدشده می‌بیند."),
    field("برنامهٔ درمان (اختیاری)", plan, "پس از تأیید، مراجع این بخش را در پروندهٔ خود می‌بیند."),
    note.status === "confirmed" && sessionThemesPanel(n.booking_id, true),
    note.transcript && h("details", {}, h("summary", {}, "متن کامل گفت‌وگو"),
      h("p", { class: "transcript" }, note.transcript)),
    h("div", { class: "row" }, save, discard, referral)));
}

async function renderNotes(view, ctx) {
  const [, sub, booking] = location.hash.split("/");
  if (sub === "assessment" && booking) return renderAssessmentEditor(view, booking);
  if (sub === "attendance" && booking) return renderSessionAttendance(view, booking, true);
  if (sub === "consent" && booking) return renderSessionConsentReceipts(view, booking, "notes");
  if (sub === "feedback" && booking) return renderSharedFeedback(view, booking);
  if (sub === "shared-feedback") {
    return booking ? renderSharedFeedback(view, booking, true)
      : renderSharedFeedbackInbox(view, ctx.me.demo_feedback_summary);
  }
  if (sub === "support" && booking) return renderTechnicalReport(view, booking, "notes");
  const panel = h("section", { class: "card" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "خلاصهٔ جلسه‌ها"),
    SHOW_POST_MVP && h("a", { class: "btn ghost small", href: "#notes/shared-feedback" }, "امتیازهای مشترک")), panel,
    careGoalsPanel({ therapist: true }));
  const [notes, manual] = await Promise.all([api("GET", "/therapist/notes"), api("GET", "/therapist/notes/manual")]);
  if (!panel.isConnected) return;
  const list = [...notes, ...manual].sort((a, b) => Date.parse(b.start_at) - Date.parse(a.start_at));
  if (!list.length) {
    panel.replaceChildren(h("p", { class: "muted" }, "هنوز خلاصه یا جلسهٔ پایان‌یافته‌ای برای ثبت خلاصه ندارید."));
    return;
  }
  const status = h("select", {}, h("option", { value: "" }, "همهٔ وضعیت‌ها"),
    h("option", { value: "drafted" }, "در انتظار تأیید"),
    h("option", { value: "confirmed" }, "تأییدشده"),
    h("option", { value: "manual" }, "بدون خلاصه"));
  const items = list.map((n) => {
    const item = h("li", { class: "wide", "data-note-status": n.status });
    const open = h("button", { class: "btn ghost small", type: "button",
      onclick: () => busy(open, async () => { await openNote(item, n, ctx); open.remove(); }) },
    n.status === "manual" ? "نوشتن خلاصه" : "باز کردن");
    const demo = n.demo_available && h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, async () => {
        await api("POST", `/bookings/${encodeURIComponent(n.booking_id)}/note/demo`);
        if (item.isConnected) await ctx.rerender();
      }) }, "ساخت پیش‌نویس نمونه");
    const closed = Date.parse(n.start_at) <= Date.now() && !callOpen(n.start_at);
    const exercise = closed && n.status === "confirmed" && h("a", {
      class: "btn ghost small", href: `#exercises/${encodeURIComponent(n.booking_id)}`,
    }, "تعریف تمرین برای این جلسه");
    const assessment = SHOW_POST_MVP && closed && h("a", {
      class: "btn ghost small", href: `#notes/assessment/${encodeURIComponent(n.booking_id)}`,
    }, "نتیجهٔ ارزیابی");
    const attendance = closed && h("a", {
      class: "btn ghost small", href: `#notes/attendance/${encodeURIComponent(n.booking_id)}`,
    }, "وضعیت برگزاری");
    const feedback = SHOW_POST_MVP && closed && h("a", {
      class: "btn ghost small", href: `#notes/feedback/${encodeURIComponent(n.booking_id)}`,
    }, "امتیاز مشترک");
    item.append(h("div", { class: "meta" }, h("span", {}, `${faDay(n.start_at)}، ساعت ${faTime(n.start_at)}`),
      n.status === "drafted" && chip("در انتظار تأیید شما", "warn"),
      n.status === "confirmed" && chip("تأیید شده", "ok")), open, demo, exercise, assessment, attendance, feedback,
      sessionConsentReceiptLink(n.booking_id, "notes"),
      closed && technicalReportLink(n.booking_id, "notes"));
    return item;
  });
  const results = h("ul", { class: "docs" }, items);
  const empty = h("p", { class: "muted", role: "status", hidden: true }, "خلاصه‌ای با این وضعیت پیدا نشد.");
  status.addEventListener("change", () => {
    for (const row of items) row.hidden = Boolean(status.value && row.dataset.noteStatus !== status.value);
    results.hidden = items.every((row) => row.hidden);
    empty.hidden = !results.hidden;
  });
  panel.replaceChildren(field("وضعیت خلاصه", status), results, empty);
}

export const tabs = [
  { id: "profile", label: "پروفایل حرفه‌ای", render: renderProfile },
  { id: "slots", label: "زمان‌های من", render: renderSlots },
  { id: "notes", label: "خلاصه‌ها", render: renderNotes },
];
