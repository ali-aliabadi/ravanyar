import { api, busy, chip, confirmAction, faDate, field, h, toast } from "./lib.js";

const ADMIN = "/admin/assessment-instruments";
const CATALOG = "/therapist/assessment-instruments";
const PAGE_SIZE = 20;

function referenceList(path, controls) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (!list.isConnected || request !== latest) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("ul", { class: "docs" }, items.map((item) =>
      h("li", {}, h("div", { class: "meta" }, h("strong", { dir: "auto" }, item.name),
        h("small", { dir: "auto" }, `نسخهٔ ${item.edition} · ${item.publisher}`),
        h("time", { datetime: item.reviewed_at }, `بازبینی ${faDate(item.reviewed_at)}`)),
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
  const { list, load } = referenceList(CATALOG, (item) =>
    h("button", { class: "btn ghost small", type: "button", onclick: () => {
      picker.open = false;
      select(item);
    } }, "انتخاب ابزار"));
  const picker = h("details", {}, h("summary", {}, "انتخاب از مراجع بازبینی‌شده"), list);
  picker.addEventListener("toggle", () => {
    if (picker.open) load().catch(() => toast("دریافت مراجع ارزیابی ممکن نشد."));
  });
  return picker;
}

async function renderRegister(view) {
  const name = h("input", { required: true, maxlength: 120, dir: "auto" });
  const edition = h("input", { required: true, maxlength: 80, dir: "auto" });
  const publisher = h("input", { required: true, maxlength: 120, dir: "auto" });
  const source = h("input", { type: "url", required: true, maxlength: 2048, dir: "ltr" });
  const reviewed = h("input", { type: "checkbox", required: true });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت مرجع");
  const form = h("form", { class: "stack" }, field("نام ابزار", name), field("نسخه", edition),
    field("ناشر", publisher), field("نشانی عمومی منبع", source),
    h("div", { class: "checks" }, h("label", {}, reviewed, "حقوق ارجاع به این نسخه را بررسی کرده‌ام.")),
    h("div", {}, save));
  const editor = h("details", { class: "card" }, h("summary", {}, "ثبت مرجع ارزیابی"), form);
  const { list, load } = referenceList(ADMIN, (item, reload) => item.withdrawn_at
    ? [chip("برداشته‌شده", "off"), h("button", { class: "btn ghost small", type: "button", onclick: () => {
      name.value = item.name;
      edition.value = item.edition;
      publisher.value = item.publisher;
      source.value = item.source_url;
      reviewed.checked = false;
      editor.open = true;
      name.focus();
    } }, "بازبینی دوباره")]
    : h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
      const button = event.currentTarget;
      if (!await confirmAction("برداشتن مرجع", "درمانگران دیگر این نسخه را در فهرست مراجع نمی‌بینند.",
        "برداشتن مرجع") || !list.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", `${ADMIN}/${encodeURIComponent(item.id)}`);
        if (list.isConnected) await reload();
      });
    } }, "برداشتن مرجع"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مراجع ابزارهای ارزیابی")), editor,
    h("section", { class: "card" }, list));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { name: name.value.trim(), edition: edition.value.trim(), publisher: publisher.value.trim(),
      source_url: source.value.trim(), rights_reviewed: reviewed.checked };
    busy(save, async () => {
      await api("POST", ADMIN, payload);
      if (!form.isConnected) return;
      form.reset();
      editor.open = false;
      await load();
    });
  });
  await load();
}

export const instrumentsAdminTab = { id: "assessment-instruments", label: "مراجع ارزیابی", render: renderRegister };
