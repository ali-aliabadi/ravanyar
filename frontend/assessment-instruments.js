import { api, busy, chip, confirmAction, faDate, field, h, toast } from "./lib.js";

const ADMIN = "/admin/assessment-instruments";
const CATALOG = "/therapist/assessment-instruments";
const PAGE_SIZE = 20;
const PURPOSES = {
  unspecified: "تعیین‌نشده", personality: "شخصیت", interests: "علایق", skills: "مهارت‌ها",
  aptitude: "استعدادها", other: "هدف دیگر",
};
const AGE_GROUPS = {
  unspecified: "تعیین‌نشده", children: "کودکان", adolescents: "نوجوانان", adults: "بزرگسالان",
};
const USAGE_SCOPES = {
  "": "ثبت‌نشده", reference_only: "ارجاع به منبع", publisher_form: "اجرای فرم رسمی ناشر",
  app_administration: "اجرا در سامانه طبق شرایط ثبت‌شده",
};

function options(labels) {
  return Object.entries(labels).map(([value, label]) => h("option", { value }, label));
}

function evidenceNotes(evidence) {
  return evidence && h("details", {},
    h("summary", {}, "شواهد و تفسیر"),
    h("div", { class: "stack" },
      evidence.population && h("p", { dir: "auto" }, "جمعیت بررسی‌شده: ", evidence.population),
      evidence.interpretation && h("p", { dir: "auto" }, "شرایط تفسیر: ", evidence.interpretation),
      h("a", { href: evidence.source_url, target: "_blank", rel: "noopener noreferrer" }, "منبع شواهد")));
}

function usageTerms(terms) {
  return h("div", { class: "stack" },
    h("small", {}, `محدودهٔ استفاده: ${USAGE_SCOPES[terms?.scope ?? ""]}`),
    terms && h("a", { href: terms.source_url, target: "_blank", rel: "noopener noreferrer" }, "شرایط استفاده"));
}

function referenceList(path, controls, filters = () => ({})) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const query = new URLSearchParams({ page, ...filters() });
    const { items, count } = await api("GET", `${path}?${query}`);
    if (!list.isConnected || request !== latest) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("ul", { class: "docs" }, items.map((item) =>
      h("li", {}, h("div", { class: "meta" }, h("strong", { dir: "auto" }, item.name),
        h("small", { dir: "auto" }, `نسخهٔ ${item.edition} · ${item.publisher}`),
        h("small", {}, `هدف: ${PURPOSES[item.purpose] ?? PURPOSES.unspecified}`
          + ` · گروه سنی: ${AGE_GROUPS[item.age_group] ?? AGE_GROUPS.unspecified}`),
        h("time", { datetime: item.reviewed_at }, `بازبینی ${faDate(item.reviewed_at)}`),
        usageTerms(item.usage_terms),
        evidenceNotes(item.evidence)),
        h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: item.source_url, target: "_blank", rel: "noopener noreferrer" },
            "منبع ناشر"), controls(item, load)))))
      : h("p", { class: "muted" }, "هنوز مرجعی در این فهرست نیست."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  return { list, load };
}

export function instrumentPicker(select) {
  const purpose = h("select", {}, h("option", { value: "" }, "همهٔ هدف‌ها"), options(PURPOSES));
  const ageGroup = h("select", {}, h("option", { value: "" }, "همهٔ گروه‌ها"), options(AGE_GROUPS));
  const { list, load } = referenceList(CATALOG, (item) =>
    h("button", { class: "btn ghost small", type: "button", onclick: () => {
      picker.open = false;
      select(item);
    } }, "انتخاب ابزار"), () => ({
    ...(purpose.value && { purpose: purpose.value }),
    ...(ageGroup.value && { age_group: ageGroup.value }),
  }));
  const picker = h("details", {}, h("summary", {}, "انتخاب از مراجع بازبینی‌شده"),
    h("div", { class: "row" }, field("هدف", purpose), field("گروه سنی", ageGroup)), list);
  const refresh = () => load().catch(() => toast("دریافت مراجع ارزیابی ممکن نشد."));
  purpose.addEventListener("change", refresh);
  ageGroup.addEventListener("change", refresh);
  picker.addEventListener("toggle", () => {
    if (picker.open) refresh();
  });
  return picker;
}

async function renderRegister(view) {
  const name = h("input", { required: true, maxlength: 120, dir: "auto" });
  const edition = h("input", { required: true, maxlength: 80, dir: "auto" });
  const publisher = h("input", { required: true, maxlength: 120, dir: "auto" });
  const source = h("input", { type: "url", required: true, maxlength: 2048, dir: "ltr" });
  const purpose = h("select", {}, options(PURPOSES));
  const ageGroup = h("select", {}, options(AGE_GROUPS));
  const evidenceUrl = h("input", { type: "url", maxlength: 2048, dir: "ltr" });
  const population = h("input", { maxlength: 240, dir: "auto" });
  const interpretation = h("textarea", { maxlength: 500, rows: 3, dir: "auto" });
  const usage = h("select", {}, options(USAGE_SCOPES));
  const termsUrl = h("input", { type: "url", maxlength: 2048, dir: "ltr", disabled: true });
  function syncUsage() {
    termsUrl.disabled = !usage.value;
    termsUrl.required = Boolean(usage.value);
  }
  usage.addEventListener("change", syncUsage);
  function requireEvidenceSource() {
    evidenceUrl.required = Boolean(population.value.trim() || interpretation.value.trim());
  }
  population.addEventListener("input", requireEvidenceSource);
  interpretation.addEventListener("input", requireEvidenceSource);
  const reviewed = h("input", { type: "checkbox", required: true });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت مرجع");
  const form = h("form", { class: "stack" }, field("نام ابزار", name), field("نسخه", edition),
    field("ناشر", publisher), field("نشانی عمومی منبع", source),
    h("div", { class: "row" }, field("هدف", purpose), field("گروه سنی", ageGroup)),
    field("نشانی شواهد اعتبار ابزار", evidenceUrl),
    field("جمعیت بررسی‌شده در شواهد", population),
    field("شرایط تخصصی تفسیر", interpretation),
    field("محدودهٔ استفاده", usage), field("نشانی عمومی شرایط استفاده", termsUrl),
    h("div", { class: "checks" }, h("label", {}, reviewed, "حقوق ارجاع به این نسخه را بررسی کرده‌ام.")),
    h("div", {}, save));
  const editor = h("details", { class: "card" }, h("summary", {}, "ثبت مرجع ارزیابی"), form);
  const { list, load } = referenceList(ADMIN, (item, reload) => [
    h("button", { class: "btn ghost small", type: "button", onclick: () => {
      name.value = item.name;
      edition.value = item.edition;
      publisher.value = item.publisher;
      source.value = item.source_url;
      purpose.value = item.purpose ?? "unspecified";
      ageGroup.value = item.age_group ?? "unspecified";
      evidenceUrl.value = item.evidence?.source_url ?? "";
      population.value = item.evidence?.population ?? "";
      interpretation.value = item.evidence?.interpretation ?? "";
      usage.value = item.usage_terms?.scope ?? "";
      termsUrl.value = item.usage_terms?.source_url ?? "";
      syncUsage();
      requireEvidenceSource();
      reviewed.checked = false;
      editor.open = true;
      name.focus();
    } }, "بازبینی دوباره"),
    item.withdrawn_at ? chip("برداشته‌شده", "off")
      : h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction("برداشتن مرجع", "درمانگران دیگر این نسخه را در فهرست مراجع نمی‌بینند.",
          "برداشتن مرجع") || !list.isConnected) return;
        await busy(button, async () => {
          await api("DELETE", `${ADMIN}/${encodeURIComponent(item.id)}`);
          if (list.isConnected) await reload();
        });
      } }, "برداشتن مرجع"),
  ]);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مراجع ابزارهای ارزیابی")), editor,
    h("section", { class: "card" }, list));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { name: name.value.trim(), edition: edition.value.trim(), publisher: publisher.value.trim(),
      source_url: source.value.trim(), rights_reviewed: reviewed.checked,
      purpose: purpose.value, age_group: ageGroup.value,
      usage_terms: usage.value ? { scope: usage.value, source_url: termsUrl.value.trim() } : null,
      evidence: evidenceUrl.value ? { source_url: evidenceUrl.value.trim(),
        population: population.value.trim(), interpretation: interpretation.value.trim() } : null };
    busy(save, async () => {
      await api("POST", ADMIN, payload);
      if (!form.isConnected) return;
      form.reset();
      requireEvidenceSource();
      syncUsage();
      editor.open = false;
      await load();
    });
  });
  await load();
}

export const instrumentsAdminTab = { id: "assessment-instruments", label: "مراجع ارزیابی", render: renderRegister };
