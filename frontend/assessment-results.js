import { api, busy, confirmAction, fa, faDay, faTime, field, h, tehranDay, toast } from "./lib.js";
import { instrumentPicker } from "./assessment-instruments.js";
import { resourceLink } from "./explore.js";
import { CAREER_AREAS, CAREER_EDITION, CAREER_INSTRUMENT, CAREER_INTERESTS_HASH,
  careerScoreList, renderCareerInterests } from "./assessment-career-interests.js";

const CLIENT = "/me/record/assessments";
const CLINICIAN = "/therapist/assessments";
const PAGE_SIZE = 20;
const ASSESSMENT_DATE = new Intl.DateTimeFormat("fa-IR", { timeZone: "UTC" });
const SCORE_CHANGE = new Intl.NumberFormat("fa-IR", { signDisplay: "exceptZero" });

function resultCard(item, action) {
  return h("article", { class: "card stack" },
    h("h2", { dir: "auto" }, item.instrument),
    item.instrument_version && h("small", { dir: "auto" }, `نسخهٔ ابزار ${item.instrument_version}`),
    h("time", { datetime: item.assessed_on },
      ASSESSMENT_DATE.format(new Date(item.assessed_on))),
    h("p", { class: "transcript", dir: "auto" }, item.result),
    item.career_interest_scores && h("section", { class: "stack" },
      h("h3", {}, "نمره‌های تأییدشدهٔ علاقهٔ شغلی"), careerScoreList(item.career_interest_scores)),
    item.resource && h("div", {}, resourceLink(item.resource, item.resource.title)), action);
}

function compareCareerScores([older, newer]) {
  const earlierScores = older.career_interest_scores;
  const laterScores = newer.career_interest_scores;
  if (!earlierScores || !laterScores || older.assessed_on === newer.assessed_on) return null;
  const dateCell = (item) => h("th", { scope: "col" }, h("time", { datetime: item.assessed_on },
    ASSESSMENT_DATE.format(new Date(item.assessed_on))));
  return h("section", { class: "card stack" }, h("h3", {}, "تغییر نمره‌های علاقهٔ شغلی"),
    h("div", { class: "assessment-score-table" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "حوزه"),
        dateCell(older), dateCell(newer), h("th", { scope: "col" }, "تغییر"))),
      h("tbody", {}, CAREER_AREAS.map(([key, , label]) => h("tr", {},
        h("th", { scope: "row" }, label), h("td", {}, fa(earlierScores[key])),
        h("td", {}, fa(laterScores[key])), h("td", { dir: "ltr" },
          SCORE_CHANGE.format(laterScores[key] - earlierScores[key]))))))));
}

async function renderAssessmentDetail(view, identity) {
  const panel = h("div", { class: "stack", "aria-live": "polite" },
    h("p", { role: "status" }, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "نتیجهٔ ارزیابی"),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: "#record/timeline" }, "بازگشت به رویدادها"),
      h("a", { class: "btn ghost small", href: "#record/assessments" }, "همهٔ نتیجه‌های ارزیابی"))), panel);
  try {
    const item = await api("GET", `${CLIENT}/${encodeURIComponent(identity)}`);
    if (panel.isConnected) panel.replaceChildren(resultCard(item));
  } catch (error) {
    if (!panel.isConnected) return;
    if (error.status !== 404) throw error;
    panel.replaceChildren(h("p", { class: "card muted" }, "این نتیجهٔ ارزیابی در پرونده در دسترس نیست."));
  }
}

export async function renderClientAssessments(view, identity) {
  if (location.hash === CAREER_INTERESTS_HASH) return renderCareerInterests(view);
  if (identity) return renderAssessmentDetail(view, identity);
  const panel = h("div", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "نتیجه‌های ارزیابی"),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: "#record" }, "بازگشت به پرونده"),
      h("a", { class: "btn ghost small", href: CAREER_INTERESTS_HASH }, "شناخت علاقه‌های شغلی"))), panel);
  let latest = 0;
  let page = 1;
  let count = 0;
  let items = [];
  let selected = [];

  const sameEdition = (first, second) => first.instrument === second.instrument
    && first.instrument_version === second.instrument_version;
  const sameEntry = (first, second) => sameEdition(first, second)
    && first.assessed_on === second.assessed_on && first.result === second.result
    && CAREER_AREAS.every(([key]) => first.career_interest_scores?.[key] === second.career_interest_scores?.[key]);

  function showComparison() {
    latest++;
    const pair = [...selected].sort((first, second) => first.assessed_on.localeCompare(second.assessed_on));
    const back = h("button", { class: "btn ghost small", type: "button", onclick: () => showList().focus() },
      "بازگشت به نتیجه‌ها");
    panel.replaceChildren(h("div", { class: "row" }, h("h2", {}, "مرور دو نتیجه"), back),
      compareCareerScores(pair),
      h("div", { class: "directory-grid" }, pair.map((item) => resultCard(item))));
    back.focus();
  }

  function showList(focusIndex) {
    const cards = items.map((item, index) => {
      const chosen = selected.some((previous) => sameEntry(previous, item));
      const selectable = selected.length === 0 || (selected.length === 1 && sameEdition(selected[0], item));
      const action = item.instrument_version && h("button", { class: "btn ghost small", type: "button",
        "aria-pressed": String(chosen), disabled: !chosen && !selectable, onclick: () => {
          selected = chosen ? selected.filter((previous) => !sameEntry(previous, item)) : [...selected, item];
          showList(index);
        } }, chosen ? "برداشتن انتخاب" : "انتخاب برای مرور");
      return resultCard(item, action);
    });
    const compare = h("button", { class: "btn primary small", type: "button",
      disabled: selected.length !== 2, onclick: showComparison }, "مرور کنار هم");
    const showControls = selected.length > 0 || items.some((item) => item.instrument_version);
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(showControls && h("div", { class: "row" },
      h("small", { class: "muted" }, "دو نتیجه از یک ابزار و نسخه انتخاب کنید."), compare),
      cards.length ? h("div", { class: "stack" }, cards)
        : h("p", { class: "muted" }, "هنوز نتیجه‌ای ثبت نشده است."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
    if (focusIndex !== undefined) cards[focusIndex]?.querySelector("button")?.focus();
    return compare;
  }

  async function load(target = 1) {
    const request = ++latest;
    const result = await api("GET", `${CLIENT}?page=${target}`);
    if (!panel.isConnected || request !== latest) return;
    page = target;
    count = result.count;
    items = result.items;
    showList();
  }

  await load();
}

export async function renderAssessmentEditor(view, booking) {
  const path = `${CLINICIAN}/${encodeURIComponent(booking)}`;
  const panel = h("section", { class: "card stack" }, h("p", { role: "status" }, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "نتیجهٔ ارزیابی جلسه"),
    h("a", { class: "btn ghost small", href: "#notes" }, "بازگشت به خلاصه‌ها")), panel);
  const [{ start_at, assessment, professional }, catalog] = await Promise.all([
    api("GET", path), api("GET", "/resources").catch(() => null),
  ]);
  if (!panel.isConnected) return;
  const instrument = h("input", { maxlength: 120, required: true, dir: "auto" });
  const version = h("input", { maxlength: 80, dir: "auto" });
  const date = h("input", { type: "date", max: tehranDay(Date.now()), required: true });
  const result = h("textarea", { rows: 5, maxlength: 2000, required: true, dir: "auto" });
  const scores = h("input", { maxlength: 240, dir: "auto" });
  const interpretation = h("textarea", { rows: 4, maxlength: 2000, dir: "auto" });
  scores.value = professional?.scores ?? "";
  interpretation.value = professional?.interpretation ?? "";
  const resource = catalog && h("select", {}, h("option", { value: "" }, "بدون منبع"),
    catalog.map((item) => h("option", { value: item.id }, item.title)));
  if (resource) resource.value = assessment?.resource?.id ?? "";
  const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت در پروندهٔ مراجع");
  const remove = h("button", { type: "button", class: "btn danger small" }, "حذف نتیجه");
  instrument.value = assessment?.instrument ?? "";
  version.value = assessment?.instrument_version ?? "";
  date.value = assessment?.assessed_on ?? tehranDay(start_at);
  result.value = assessment?.result ?? "";
  remove.hidden = !assessment;
  const careerInputs = CAREER_AREAS.map(([key, english, label]) => {
    const input = h("input", { type: "number", min: 0, max: 10, step: 1, inputmode: "numeric" });
    input.value = assessment?.career_interest_scores?.[key] ?? "";
    return { key, input, label: `${label} · ${english}` };
  });
  const careerFieldset = h("fieldset", { class: "stack", hidden: true, disabled: true },
    h("legend", {}, "نمره‌های نسخهٔ کاغذی علاقهٔ شغلی"),
    h("div", { class: "row" }, careerInputs.map(({ label, input }) => field(label, input))));
  function syncCareerFields() {
    const matches = instrument.value.trim() === CAREER_INSTRUMENT && version.value.trim() === CAREER_EDITION;
    careerFieldset.hidden = careerFieldset.disabled = !matches;
    const hasScores = careerInputs.some(({ input }) => input.value !== "");
    for (const { input } of careerInputs) input.required = matches && hasScores;
  }
  const useCareer = h("button", { class: "btn ghost small", type: "button", onclick: () => {
    instrument.value = CAREER_INSTRUMENT;
    version.value = CAREER_EDITION;
    syncCareerFields();
    careerInputs[0].input.focus();
  } }, "انتخاب فرم کاغذی علاقهٔ شغلی");
  instrument.addEventListener("input", syncCareerFields);
  version.addEventListener("input", syncCareerFields);
  careerFieldset.addEventListener("input", syncCareerFields);
  syncCareerFields();
  const picker = instrumentPicker(({ name, edition }) => {
    instrument.value = name;
    version.value = edition;
    syncCareerFields();
    instrument.focus();
  });
  const form = h("form", { class: "stack" }, picker, useCareer, field("نام ابزار ارزیابی", instrument),
    field("نسخهٔ ابزار (اختیاری)", version), field("تاریخ انجام ارزیابی", date),
    field("نتیجه برای مراجع", result), careerFieldset,
    resource && field("منبع آموزشی پیشنهادی", resource),
    h("details", { open: Boolean(professional) },
      h("summary", {}, "گزارش تخصصی درمانگر"),
      h("div", { class: "stack" },
        field("نمره‌های ثبت‌شده", scores), field("تفسیر تخصصی", interpretation,
          "گزارش تخصصی در صفحهٔ ارزیابی درمانگر این جلسه دیده می‌شود."))),
    h("div", { class: "row" }, save, remove));
  panel.replaceChildren(h("p", {}, `جلسهٔ ${faDay(start_at)}، ساعت ${faTime(start_at)}`),
    h("p", { class: "muted" }, "با ثبت نتیجه، مراجع همین جلسه آن را در پروندهٔ خود می‌بیند."), form);

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { instrument: instrument.value.trim(), instrument_version: version.value.trim(),
      assessed_on: date.value, result: result.value.trim(),
      professional: { scores: scores.value.trim(), interpretation: interpretation.value.trim() } };
    payload.career_interest_scores = !careerFieldset.disabled && careerInputs.some(({ input }) => input.required)
      ? Object.fromEntries(careerInputs.map(({ key, input }) => [key, input.valueAsNumber])) : null;
    if (resource) payload.resource_id = resource.value || null;
    busy(save, async () => {
      remove.disabled = true;
      try {
        await api("PUT", path, payload);
        if (!form.isConnected) return;
        remove.hidden = false;
        toast("نتیجه در پروندهٔ مراجع ثبت شد.", true);
      } finally {
        remove.disabled = false;
      }
    });
  });
  remove.addEventListener("click", async () => {
    const ok = await confirmAction("حذف نتیجهٔ ارزیابی", "این نتیجه از پروندهٔ مراجع پاک می‌شود.", "حذف نتیجه");
    if (!ok || !form.isConnected) return;
    await busy(remove, async () => {
      save.disabled = true;
      try {
        await api("DELETE", path);
        if (!form.isConnected) return;
        instrument.value = "";
        version.value = "";
        date.value = tehranDay(start_at);
        result.value = "";
        scores.value = "";
        interpretation.value = "";
        for (const { input } of careerInputs) input.value = "";
        syncCareerFields();
        if (resource) resource.value = "";
        remove.hidden = true;
        instrument.focus();
        toast("نتیجه حذف شد.", true);
      } finally {
        save.disabled = false;
      }
    });
  });
}
