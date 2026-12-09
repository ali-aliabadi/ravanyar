import { api, busy, chip, confirmAction, fa, faDay, faTime, field, h, tehranDay, tehranIso } from "./lib.js";
import { DELIVERY, registrationControls, renderWorkshopRegistrations } from "./workshop-registrations.js";
import { workshopBreakoutExercise, workshopHandout, workshopInstructions, workshopRecap } from "./workshop-instructions.js";
import { attendanceForm, workshopRunning } from "./workshop-attendance.js";
import { workshopCertificate } from "./workshop-certificate.js";
import { privateRating } from "./private-rating.js";
import { renderWorkshopCheckouts } from "./workshop-checkout.js";
import { workshopOrganizerRoster } from "./workshop-roster.js";
import { workshopRound } from "./workshop-round.js";
import { workshopAgenda } from "./workshop-agenda.js";
import { workshopDiscussion } from "./workshop-discussion.js";
import { hasAcademicTurns, workshopTurns } from "./workshop-turn-queue.js";
import { renderWorkshopBroadcast, workshopBroadcastLink } from "./workshop-broadcast.js";
import { workshopUsefulness, workshopUsefulnessReport } from "./workshop-usefulness.js";
import { STUDY_CASE_TITLES, studyCaseLink } from "./study-cases.js";
import { READING_TITLES, researchReadingLink } from "./research-readings.js";

const PUBLIC = "/workshops";
const OWN = "/therapist/workshops";
const PAGE_SIZE = 20;
const AUDIENCES = {
  general: "بزرگسالان", couples: "زوج‌ها", caregivers: "والدین و مراقبان", professionals: "متخصصان",
};
const audienceOptions = () => Object.entries(AUDIENCES).map(([value, label]) => h("option", { value }, label));
const time = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Tehran", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const local = (iso) => `${tehranDay(iso)}T${time.format(new Date(iso))}`;
const instant = (value) => tehranIso(value.slice(0, 10), value.slice(11, 16));

const CASE_MATERIAL = {
  field: "study_case", route: "study-case", key: "case", titles: STUDY_CASE_TITLES,
  empty: "بدون پروندهٔ آموزشی", label: "روایت ساختگی روان‌یار",
  title: "پیوند مطالعهٔ موردی", save: "ذخیرهٔ پروندهٔ آموزشی",
};
const RESEARCH_MATERIAL = {
  field: "research_reading", route: "reading", key: "reading", titles: READING_TITLES,
  empty: "بدون مطالعهٔ پژوهشی", label: "منبع پژوهشی روان‌یار",
  title: "پیوند مطالعهٔ پژوهش", save: "ذخیرهٔ مطالعهٔ پژوهش",
};

function academicMaterialEditor(item, material, refresh) {
  const choice = h("select", {}, h("option", { value: "" }, material.empty),
    Object.entries(material.titles).map(([id, title]) => h("option", { value: id }, title)));
  choice.value = item[material.field] ?? "";
  const save = h("button", { type: "submit", class: "btn ghost small" }, material.save);
  const form = h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    busy(save, async () => {
      await api("PUT", `${OWN}/${encodeURIComponent(item.id)}/${material.route}`,
        { [material.key]: choice.value || null });
      if (form.isConnected) await refresh();
    });
  } }, field(material.label, choice), save);
  return h("details", {}, h("summary", {}, material.title), form);
}

async function renderWorkshops(view, ctx) {
  const own = ctx.me.role === "therapist";
  const [, sub, identity, source] = location.hash.split("/");
  if (sub === "live" && identity) return renderWorkshopBroadcast(view, identity, own);
  if (!own && sub === "payments") return renderWorkshopCheckouts(view, identity, {
    sandbox: ctx.paymentSandbox, liveVerification: ctx.paymentLiveVerification, source,
  });
  if (!own && sub === "certificate" && identity) return workshopCertificate(view, identity);
  if (!own && sub === "feedback" && identity) {
    await privateRating(view, {
      path: `${PUBLIC}/${encodeURIComponent(identity)}/feedback`,
      title: "ارزیابی کارگاه", backHref: "#workshops/registrations", backText: "بازگشت به رزروهای کارگاه",
      question: "تجربهٔ شما از کارگاه", removeText: "امتیاز این کارگاه حذف می‌شود.",
    });
    if (location.hash === `#workshops/feedback/${identity}` && view.querySelector("form")) {
      view.append(workshopUsefulness(identity));
    }
    return;
  }
  if (!own && location.hash === "#workshops/registrations") return renderWorkshopRegistrations(view);
  const study = !own && sub === "study-cases";
  const research = !own && sub === "research";
  const heading = study ? "گروه‌های مطالعهٔ موردی" : research ? "گروه‌های مطالعهٔ پژوهش" : "کارگاه‌های آموزشی";
  const listing = h("section", { class: "stack", "aria-live": "polite" });
  const title = h("input", { type: "text", maxlength: 120, required: true, dir: "auto" });
  const description = h("textarea", { rows: 4, maxlength: 2000, required: true, dir: "auto" });
  const objectives = h("textarea", { rows: 4, dir: "auto" });
  const start = h("input", { type: "datetime-local", required: true });
  const end = h("input", { type: "datetime-local", required: true });
  const capacity = h("input", { type: "number", min: 1, max: 10000, required: true });
  const groupSize = h("input", { type: "number", min: 2, max: 8 });
  const price = h("input", { type: "number", min: 1000, max: 1e12, step: 1 });
  const delivery = h("select", {}, Object.entries(DELIVERY).map(([value, label]) => h("option", { value }, label)));
  const audience = h("select", {}, audienceOptions());
  const filter = h("select", {}, h("option", { value: "" }, "همهٔ مخاطبان"), audienceOptions());
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const newDraft = h("button", { type: "button", class: "btn ghost small" }, "پیش‌نویس تازه");
  const form = h("form", { class: "stack" }, field("نام کارگاه", title),
    field("توضیح عمومی کارگاه", description),
    field("هدف‌های یادگیری (اختیاری)", objectives, "حداکثر ۶ هدف، هر هدف در یک خط و تا ۱۸۰ نویسه."),
    field("شیوهٔ برگزاری", delivery), field("مخاطب کارگاه", audience),
    field("شروع (تهران)", start), field("پایان (تهران)", end), field("ظرفیت", capacity),
    field("قیمت به ریال (اختیاری)", price, "برای ارائهٔ رایگان، قیمت را خالی بگذارید."),
    field("اندازهٔ گروه تمرین (اختیاری)", groupSize, "برای تمرین گروهی ۲ تا ۸ نفر انتخاب کنید."),
    h("div", { class: "row" }, save, newDraft));
  const label = h("summary", {}, "کارگاه تازه");
  const editor = h("details", { class: "card", hidden: true }, label, form);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, heading),
    (study || research) && h("a", { class: "btn ghost small", href: "#workshops" }, "همهٔ کارگاه‌ها"),
    !own && !study && h("a", { class: "btn ghost small", href: "#workshops/study-cases" }, "گروه‌های مطالعهٔ موردی"),
    !own && !research && h("a", { class: "btn ghost small", href: "#workshops/research" }, "گروه‌های مطالعهٔ پژوهش"),
    !own && h("a", { class: "btn ghost small", href: "#workshops/registrations" }, "رزروهای کارگاه")),
    own ? editor : h("div", { class: "card" }, field("مخاطب کارگاه", filter)), listing);
  let editing = "";
  let request = 0;
  let currentPage = 1;
  let approved = false;

  function setDraft(item) {
    editing = item?.id ?? "";
    title.value = item?.title ?? "";
    description.value = item?.description ?? "";
    objectives.value = (item?.objectives ?? []).join("\n");
    objectives.setCustomValidity("");
    delivery.value = item?.delivery ?? "online";
    audience.value = item?.audience ?? "general";
    start.value = item ? local(item.start_at) : "";
    end.value = item ? local(item.end_at) : "";
    capacity.value = item?.capacity ?? "";
    groupSize.value = item?.group_size ?? "";
    price.value = item?.price_rial ?? "";
    label.textContent = item ? "ویرایش کارگاه" : "کارگاه تازه";
    editor.open = true;
    title.focus();
  }

  newDraft.addEventListener("click", () => setDraft());
  objectives.addEventListener("input", () => objectives.setCustomValidity(""));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = editing;
    const goals = objectives.value.split("\n").map((line) => line.trim()).filter(Boolean);
    if (goals.length > 6 || goals.some((line) => Array.from(line).length > 180)) {
      objectives.setCustomValidity("حداکثر ۶ هدف، هر هدف در یک خط و تا ۱۸۰ نویسه وارد کنید.");
      objectives.reportValidity();
      return;
    }
    const payload = { title: title.value.trim(), description: description.value.trim(), delivery: delivery.value, audience: audience.value,
      start_at: instant(start.value), end_at: instant(end.value), capacity: Number(capacity.value),
      group_size: groupSize.value ? Number(groupSize.value) : null,
      price_rial: price.value ? Number(price.value) : null, objectives: goals };
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${OWN}/${encodeURIComponent(id)}` : OWN, payload);
      if (!listing.isConnected) return;
      setDraft();
      editor.open = false;
      label.focus();
      await load(1);
    });
  });

  function controls(item, page) {
    const future = Date.parse(item.start_at) > Date.now();
    const published = Boolean(item.published_at);
    const action = published ? "برداشتن از فهرست" : "انتشار کارگاه";
    const publish = h("button", { type: "button", class: "btn ghost small" }, action);
    publish.addEventListener("click", async () => {
      const ok = await confirmAction(action, published ? "کارگاه دیگر در فهرست مراجعان نمایش داده نمی‌شود."
        : "عنوان، توضیح، زمان و قیمت کارگاه برای مراجعان نمایش داده می‌شود.", action);
      if (!ok || !listing.isConnected) return;
      await busy(publish, async () => {
        await api(published ? "DELETE" : "POST", `${OWN}/${encodeURIComponent(item.id)}/publish`);
        if (listing.isConnected) await load(page);
      });
    });
    return h("div", { class: "row" },
      chip(published ? "منتشرشده" : "پیش‌نویس", published ? "ok" : ""),
      approved && !published && h("button", { type: "button", class: "btn ghost small", onclick: () => setDraft(item) }, "ویرایش"),
      (published || (approved && future)) && publish);
  }

  async function load(page) {
    const latest = ++request;
    currentPage = page;
    const query = new URLSearchParams({ page });
    if (!own && filter.value) query.set("audience", filter.value);
    if (study) query.set("study_only", "true");
    if (research) query.set("reading_only", "true");
    const { items, count } = await api("GET", `${own ? OWN : PUBLIC}?${query}`);
    if (latest !== request || !listing.isConnected) return;
    const cards = items.map((item) => h("article", { class: "card stack" },
      h("h2", { dir: "auto" }, item.title),
      h("p", { class: "exercise-text", dir: "auto" }, item.description),
      studyCaseLink(item.study_case), researchReadingLink(item.research_reading),
      item.objectives?.length && h("div", {},
        h("h3", {}, "هدف‌های یادگیری"),
        h("ul", {}, item.objectives.map((goal) => h("li", { dir: "auto" }, goal)))),
      h("p", {}, `${faDay(item.start_at)}، ساعت ${faTime(item.start_at)} تا ${faDay(item.end_at)}، ساعت ${faTime(item.end_at)}`),
      h("div", { class: "row" }, chip(DELIVERY[item.delivery]), chip(AUDIENCES[item.audience ?? "general"]),
        h("small", {}, `ظرفیت ${fa(item.capacity)} نفر`),
        chip(item.price_rial ? `${item.price_rial.toLocaleString("fa-IR")} ریال` : "رایگان"),
        item.group_size && h("small", {}, `تمرین گروهی تا ${fa(item.group_size)} نفر`),
        item.organizer_name && h("small", {}, item.organizer_name)),
      own ? controls(item, page) : registrationControls(item, () => load(currentPage), ctx.paymentSandbox),
      ((own && approved && item.published_at) || (!own && item.registered))
        && workshopBroadcastLink(item, own),
      own && approved && !item.published_at && Date.parse(item.start_at) > Date.now()
        && [CASE_MATERIAL, RESEARCH_MATERIAL].map((material) => academicMaterialEditor(item, material, () => load(page))),
      own && approved && Date.parse(item.start_at) > Date.now() && workshopAgenda(item.id, true),
      own && approved && item.published_at && Date.parse(item.end_at) > Date.now()
        && workshopOrganizerRoster(item.id),
      own && approved && item.published_at && Date.parse(item.end_at) > Date.now()
        && (item.study_case || item.research_reading) && workshopDiscussion(item.id, true),
      own && approved && item.published_at && hasAcademicTurns(item) && workshopTurns(item.id, true),
      own && approved && Date.parse(item.end_at) > Date.now()
        && workshopInstructions(`${OWN}/${encodeURIComponent(item.id)}/instructions`, {
          edit: true, hybrid: item.delivery === "hybrid",
        }),
      own && approved && workshopHandout(`${OWN}/${encodeURIComponent(item.id)}/handout`, true),
      own && approved && item.published_at && Date.parse(item.end_at) <= Date.now()
        && (item.study_case || item.research_reading) && workshopRecap(`${OWN}/${encodeURIComponent(item.id)}/discussion-recap`, true),
      own && approved && item.published_at && Date.parse(item.end_at) <= Date.now()
        && workshopUsefulnessReport(item.id),
      own && approved && item.group_size && Date.parse(item.end_at) > Date.now()
        && workshopBreakoutExercise(`${OWN}/${encodeURIComponent(item.id)}/breakout-exercise`, true),
      own && approved && item.group_size && item.published_at && workshopRunning(item)
        && workshopRound(item.id, true),
      own && approved && item.published_at && workshopRunning(item) && attendanceForm(item.id)));
    const go = (target, text) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, text);
    listing.replaceChildren(cards.length ? h("div", { class: "directory-grid" }, cards)
      : h("p", { class: "muted" }, "هنوز کارگاهی در این فهرست نیست."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  filter.addEventListener("change", () => busy(null, () => load(1)));
  if (own) {
    const profile = await api("GET", "/therapist/profile");
    if (!listing.isConnected) return;
    approved = profile.status === "approved";
    editor.hidden = !approved;
    if (!approved) {
      editor.replaceWith(h("p", { class: "muted" }, "پس از تأیید پروفایل می‌توانید کارگاه ثبت کنید."));
    }
  }
  await load(1);
}

export const workshopsTab = { id: "workshops", label: "کارگاه‌ها", render: renderWorkshops };
