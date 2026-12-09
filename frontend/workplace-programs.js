import { api, busy, chip, confirmAction, download, faDateTime, field, h, tehranDay, tehranIso } from "./lib.js";
import { dayLabel } from "./planner-dates.js";
import { trainingNeedsReport, trainingNeedsSurvey } from "./workplace-needs.js";

const ADMIN = "/admin/workplace-programs";
const SIZE = 20;
const inviteDeadline = (day) => day && h("p", { class: "muted" },
  "آخرین روز کارکرد کد دعوت ", h("time", { datetime: day }, dayLabel(day)));
const FEEDBACK_BANDS = {
  suppressed: "برای نمایش گزارش، پاسخ‌های هر گزینه باید به حداقل تعداد برسند.",
  mostly_helpful: "برنامه برای بیشتر پاسخ‌دهندگان مفید بود.",
  mixed: "دیدگاه پاسخ‌دهندگان دربارهٔ مفید بودن برنامه متفاوت بود.",
  mostly_unhelpful: "بیشتر پاسخ‌دهندگان برنامه را مفید ندانستند.",
};

function activityList(entries, action) {
  return h("ul", { class: "docs" }, entries.map((item) =>
    h("li", {}, h("div", { class: "meta" }, h("strong", { dir: "auto" }, item.title),
      h("small", {}, `${faDateTime(item.start_at)} تا ${faDateTime(item.end_at)}`)),
    action?.(item))));
}

function programFeedback(program, invitation) {
  const section = h("section", { class: "stack", "aria-live": "polite" });
  const title = h("h3", {}, "بازخورد اختیاری برنامه");
  const confirmation = () => section.replaceChildren(title, h("p", {}, "بازخورد شما ثبت شد."));
  if (program.feedback_submitted) {
    confirmation();
    return section;
  }
  const choice = h("select", { required: true },
    h("option", { value: "" }, "انتخاب پاسخ"),
    h("option", { value: "yes" }, "مفید بود"),
    h("option", { value: "no" }, "مفید نبود"));
  const save = h("button", { class: "btn ghost small", type: "submit" }, "ثبت بازخورد");
  const form = h("form", { class: "stack" }, field("آیا برنامه برای شما مفید بود؟", choice,
    "پاسخ به شمارش کلی برنامه اضافه می‌شود. انتخاب شما پس از ارسال نهایی است."),
    h("div", {}, save));
  section.append(title, form);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const helpful = choice.value === "yes";
    if (!await confirmAction("ثبت بازخورد برنامه", "آیا می‌خواهید همین انتخاب به شمارش برنامه اضافه شود؟",
      "ثبت بازخورد") || !section.isConnected) return;
    await busy(save, async () => {
      await api("POST", "/workplace-programs/feedback", {
        code: invitation, version: program.feedback_version, helpful,
      });
      if (section.isConnected) confirmation();
    });
  });
  return section;
}

export function renderWorkplaceGuide(view) {
  const code = h("input", { type: "text", dir: "ltr", maxlength: 64, minlength: 32,
    required: true, autocomplete: "off", spellcheck: "false" });
  const open = h("button", { type: "submit", class: "btn primary small" }, "باز کردن برنامه");
  const form = h("form", { class: "card stack" }, field("کد دعوت برنامهٔ محل کار", code), h("div", {}, open));
  const result = h("div", { "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "برنامهٔ محل کار"),
    h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما")), form, result);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const invitation = code.value.trim();
    result.replaceChildren();
    busy(open, async () => {
      const program = await api("POST", "/workplace-programs/open", { code: invitation });
      if (!form.isConnected) return;
      code.value = "";
      const title = h("h2", { tabindex: -1, dir: "auto" }, program.title);
      const calendar = program.schedule?.some((item) => Date.parse(item.start_at) > Date.now())
        && h("button", { type: "button", class: "btn ghost small",
          onclick: (event) => busy(event.currentTarget, () => download("/workplace-programs/calendar",
            "program.ics", { method: "POST", body: { code: invitation } })) }, "دریافت تقویم برنامه");
      result.replaceChildren(h("section", { class: "card stack" }, title,
        h("p", { class: "learning-text", dir: "auto" }, program.overview),
        inviteDeadline(program.invite_ends_on),
        program.schedule?.length > 0 && h("section", { class: "stack" },
          h("h3", {}, "برنامهٔ آموزشی پیش رو"), activityList(program.schedule), calendar),
        program.feedback_version && programFeedback(program, invitation),
        program.needs_version && trainingNeedsSurvey(program, invitation),
        program.offers_private_consultation && h("section", { class: "stack" },
          h("h3", {}, "مشاورهٔ فردی محرمانه"),
          h("p", {}, "کد برنامه و نام محل کار شما به رزرو منتقل نمی‌شود. شرایط و هزینهٔ جلسه را در صفحهٔ درمانگر بررسی کنید."),
          h("div", {}, h("a", { class: "btn primary small", href: "#find" }, "یافتن درمانگر برای مشاوره"))),
        h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: "#workshops" }, "کارگاه‌های آموزشی"),
          !program.offers_private_consultation && h("a", { class: "btn ghost small", href: "#find" }, "یافتن درمانگر"))));
      title.focus();
    });
  });
}

function scheduleEditor(program) {
  const path = `${ADMIN}/${encodeURIComponent(program.id)}/schedule`;
  const summary = h("summary", {}, "برنامهٔ آموزشی");
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const title = h("input", { maxlength: 120, required: true, dir: "auto" });
  const start = h("input", { type: "datetime-local", required: true });
  const end = h("input", { type: "datetime-local", required: true });
  const save = h("button", { class: "btn primary small", type: "submit" }, "افزودن فعالیت");
  const form = h("form", { class: "stack" }, field("نام فعالیت", title),
    field("آغاز به وقت تهران", start), field("پایان به وقت تهران", end), h("div", {}, save));
  const panel = h("details", {}, summary, form, list);
  const instant = (value) => tehranIso(value.slice(0, 10), value.slice(11, 16));
  let latest = 0;

  async function load() {
    const request = ++latest;
    const items = await api("GET", path);
    if (!panel.isConnected || !panel.open || request !== latest) return;
    const remove = (item) => h("button", { class: "btn ghost small", type: "button",
      onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction("حذف فعالیت", "این فعالیت از برنامهٔ دعوت‌شدگان برداشته می‌شود.",
          "حذف فعالیت") || !button.isConnected) return;
        await busy(button, async () => {
          await api("DELETE", `${path}/${encodeURIComponent(item.id)}`);
          if (panel.isConnected) await load();
        });
      } }, "حذف فعالیت");
    list.replaceChildren(items.length ? activityList(items, remove)
      : h("p", { class: "muted" }, "هنوز فعالیتی برنامه‌ریزی نشده است."));
  }
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, load);
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { title: title.value.trim(), start_at: instant(start.value), end_at: instant(end.value) };
    busy(save, async () => {
      await api("POST", path, payload);
      if (!form.isConnected) return;
      form.reset();
      await load();
    });
  });
  return panel;
}

function feedbackReport(program) {
  const summary = h("summary", {}, "گزارش کلی بازخورد");
  const content = h("p", { "aria-live": "polite" });
  const panel = h("details", {}, summary, content);
  panel.addEventListener("toggle", () => {
    if (panel.open && !content.textContent) busy(summary, async () => {
      const report = await api("GET", `${ADMIN}/${encodeURIComponent(program.id)}/feedback-report`);
      if (panel.isConnected) content.textContent = FEEDBACK_BANDS[report.band];
    });
  });
  return panel;
}

async function renderAdmin(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const issued = h("div", { "aria-live": "polite" });
  const title = h("input", { maxlength: 120, required: true, dir: "auto" });
  const overview = h("textarea", { rows: 4, maxlength: 1600, required: true, dir: "auto" });
  const deadline = h("input", { type: "date", min: tehranDay(Date.now()) });
  const feedback = h("input", { type: "checkbox" });
  const needs = h("input", { type: "checkbox" });
  const consultation = h("input", { type: "checkbox" });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ساخت کد دعوت");
  const form = h("form", { class: "stack" }, field("نام برنامه", title), field("معرفی آموزشی", overview,
    "فقط متن آموزشی بنویسید. نام کارکنان، اطلاعات سازمانی محرمانه یا جزئیات پرونده‌ها را وارد نکنید."),
    field("آخرین روز کارکرد کد (اختیاری)", deadline, "کد تا پایان این روز به وقت تهران کار می‌کند."),
    h("div", { class: "checks" }, h("label", {}, feedback, "دریافت بازخورد اختیاری دعوت‌شدگان"),
      h("label", {}, needs, "پرسش اختیاری دربارهٔ موضوع آموزش بعدی"),
      h("label", {}, consultation, "نمایش مسیر مشاورهٔ فردی محرمانه")),
    h("div", {}, save));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "برنامه‌های محل کار")),
    h("details", { class: "card" }, h("summary", {}, "برنامهٔ تازه"), form), issued, list);
  let latest = 0;
  let shown = null;

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { title: title.value.trim(), overview: overview.value.trim(),
      collect_feedback: feedback.checked, collect_needs: needs.checked,
      offers_private_consultation: consultation.checked, invite_ends_on: deadline.value || null };
    busy(save, async () => {
      const invite = await api("POST", ADMIN, payload);
      if (!form.isConnected) return;
      form.reset();
      shown = invite.id;
      const code = h("input", { type: "text", dir: "ltr", readonly: true, value: invite.code });
      issued.replaceChildren(h("section", { class: "card" }, field("کد دعوت", code,
        "کد فقط در زمان ایجاد نمایش داده می‌شود. آن را در اختیار افراد دعوت‌شده قرار دهید.")));
      code.select();
      await load();
    });
  });

  function row(item, page) {
    const label = "غیرفعال کردن کد";
    const expired = item.invite_ends_on && item.invite_ends_on < tehranDay(Date.now());
    const state = item.retired_at ? "غیرفعال" : expired ? "مهلت کد تمام شده" : "کد فعال";
    const retire = !item.retired_at && h("button", { class: "btn ghost small", type: "button",
      onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction(label, "این کد دیگر برنامه را باز نمی‌کند.", label) || !button.isConnected) return;
        await busy(button, async () => {
          await api("DELETE", `${ADMIN}/${encodeURIComponent(item.id)}/invite`);
          if (shown === item.id) {
            issued.replaceChildren();
            shown = null;
          }
          if (list.isConnected) await load(page);
        });
      } }, label);
    return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, item.title),
      h("p", { class: "learning-text", dir: "auto" }, item.overview),
      h("div", { class: "row" }, chip(state, item.retired_at || expired ? "off" : "ok"), retire),
      inviteDeadline(item.invite_ends_on),
      item.collects_feedback && h("small", {}, "بازخورد اختیاری برنامه"),
      item.collects_needs && h("small", {}, "پرسش موضوع آموزش بعدی"),
      item.offers_private_consultation && h("small", {}, "مسیر مشاورهٔ فردی محرمانه"),
      item.retired_at && item.collects_feedback && feedbackReport(item),
      item.retired_at && item.collects_needs && trainingNeedsReport(item),
      !item.retired_at && !expired && scheduleEditor(item));
  }

  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${ADMIN}?page=${page}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((item) => row(item, page)))
      : h("p", { class: "muted" }, "هنوز برنامه‌ای ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}

export const workplaceAdminTab = { id: "workplace", label: "برنامه‌های محل کار", render: renderAdmin };
