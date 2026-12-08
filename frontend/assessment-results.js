import { api, busy, confirmAction, faDay, faTime, field, h, tehranDay, toast } from "./lib.js";
import { instrumentPicker } from "./assessment-instruments.js";

const CLIENT = "/me/record/assessments";
const CLINICIAN = "/therapist/assessments";
const PAGE_SIZE = 20;

export async function renderClientAssessments(view) {
  const panel = h("div", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "نتیجه‌های ارزیابی"),
    h("a", { class: "btn ghost small", href: "#record" }, "بازگشت به پرونده")), panel);
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${CLIENT}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const cards = items.map((item) => h("article", { class: "card stack" },
      h("h2", { dir: "auto" }, item.instrument),
      item.instrument_version && h("small", { dir: "auto" }, `نسخهٔ ابزار ${item.instrument_version}`),
      h("time", { datetime: item.assessed_on },
        new Date(item.assessed_on).toLocaleDateString("fa-IR", { timeZone: "UTC" })),
      h("p", { class: "transcript", dir: "auto" }, item.result)));
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(cards.length ? h("div", { class: "stack" }, cards)
      : h("p", { class: "muted" }, "هنوز نتیجه‌ای ثبت نشده است."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}

export async function renderAssessmentEditor(view, booking) {
  const path = `${CLINICIAN}/${encodeURIComponent(booking)}`;
  const panel = h("section", { class: "card stack" }, h("p", { role: "status" }, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "نتیجهٔ ارزیابی جلسه"),
    h("a", { class: "btn ghost small", href: "#notes" }, "بازگشت به خلاصه‌ها")), panel);
  const { start_at, assessment } = await api("GET", path);
  if (!panel.isConnected) return;
  const instrument = h("input", { maxlength: 120, required: true, dir: "auto" });
  const version = h("input", { maxlength: 80, dir: "auto" });
  const date = h("input", { type: "date", max: tehranDay(Date.now()), required: true });
  const result = h("textarea", { rows: 5, maxlength: 2000, required: true, dir: "auto" });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت در پروندهٔ مراجع");
  const remove = h("button", { type: "button", class: "btn danger small" }, "حذف نتیجه");
  instrument.value = assessment?.instrument ?? "";
  version.value = assessment?.instrument_version ?? "";
  date.value = assessment?.assessed_on ?? tehranDay(start_at);
  result.value = assessment?.result ?? "";
  remove.hidden = !assessment;
  const picker = instrumentPicker(({ name, edition }) => {
    instrument.value = name;
    version.value = edition;
    instrument.focus();
  });
  const form = h("form", { class: "stack" }, picker, field("نام ابزار ارزیابی", instrument),
    field("نسخهٔ ابزار (اختیاری)", version), field("تاریخ انجام ارزیابی", date), field("نتیجه به قلم درمانگر", result),
    h("div", { class: "row" }, save, remove));
  panel.replaceChildren(h("p", {}, `جلسهٔ ${faDay(start_at)}، ساعت ${faTime(start_at)}`),
    h("p", { class: "muted" }, "با ثبت نتیجه، مراجع همین جلسه آن را در پروندهٔ خود می‌بیند."), form);

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { instrument: instrument.value.trim(), instrument_version: version.value.trim(),
      assessed_on: date.value, result: result.value.trim() };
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
        remove.hidden = true;
        instrument.focus();
        toast("نتیجه حذف شد.", true);
      } finally {
        save.disabled = false;
      }
    });
  });
}
