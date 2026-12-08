import { api, busy, chip, confirmAction, fa, field, h } from "./lib.js";

const PATH = "/marketplace";
const ADMIN = `/admin${PATH}`;
const PAGE_SIZE = 20;
const KINDS = { book: "کتاب", course: "دورهٔ آموزشی", tool: "ابزار آموزشی" };
const kinds = () => Object.entries(KINDS).map(([value, label]) => h("option", { value }, label));

function product(item, controls) {
  return h("article", { class: "card stack" }, h("div", { class: "row" },
    h("h2", { class: "grow", dir: "auto" }, item.title), item.sponsored && chip("تبلیغ", "warn")),
  h("p", { class: "exercise-text", dir: "auto" }, item.description),
  h("div", { class: "row" }, chip(KINDS[item.kind]), h("small", { dir: "auto" }, item.seller_name),
    item.price_rial !== null && h("strong", {}, item.price_rial === 0 ? "رایگان"
      : `${fa(item.price_rial.toLocaleString("fa-IR"))} ریال`)), controls);
}

function listingPanel(list, path, render) {
  let latest = 0;
  return async function load(page, kind = "") {
    const request = ++latest;
    const query = new URLSearchParams({ page: String(page) });
    if (kind) query.set("kind", kind);
    const { items, count } = await api("GET", `${path}?${query}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, text) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target, kind)) }, text);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((item) => render(item, page)))
      : h("p", { class: "muted" }, "هنوز محصولی در این فهرست نیست."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  };
}

async function renderCatalog(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const kind = h("select", {}, h("option", { value: "" }, "همهٔ قالب‌ها"), kinds());
  const load = listingPanel(list, PATH, (item) => product(item));
  kind.addEventListener("change", () => busy(kind, () => load(1, kind.value)));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "فروشگاه روان‌یار")),
    h("div", { class: "card" }, field("نوع محصول", kind)), list);
  await load(1);
}

async function renderAdministration(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const title = h("input", { type: "text", maxlength: 120, required: true, dir: "auto" });
  const seller = h("input", { type: "text", maxlength: 80, required: true, dir: "auto" });
  const description = h("textarea", { rows: 3, maxlength: 1600, required: true, dir: "auto" });
  const price = h("input", { type: "number", min: 0, max: 1000000000000 });
  const kind = h("select", {}, kinds());
  const sponsor = h("input", { type: "checkbox" });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const reset = h("button", { type: "button", class: "btn ghost small" }, "محصول تازه");
  const caption = h("summary", {}, "محصول تازه");
  const form = h("form", { class: "stack" }, field("نام محصول", title), field("توضیح", description),
    field("نام عمومی فروشنده", seller), field("نوع محصول", kind), field("قیمت (ریال)", price),
    h("div", { class: "checks" }, h("label", {}, sponsor, "محصول تبلیغاتی")), h("div", { class: "row" }, save, reset));
  const editor = h("details", { class: "card" }, caption, form);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مدیریت فروشگاه")), editor, list);
  let editing = "";

  function draft(item) {
    editing = item?.id ?? "";
    title.value = item?.title ?? "";
    description.value = item?.description ?? "";
    seller.value = item?.seller_name ?? "";
    kind.value = item?.kind ?? "book";
    price.value = item?.price_rial ?? "";
    sponsor.checked = Boolean(item?.sponsored);
    caption.textContent = item ? "ویرایش محصول" : "محصول تازه";
    editor.open = true;
    title.focus();
  }

  function controls(item, page) {
    const published = Boolean(item.published_at);
    const action = published ? "برداشتن از فهرست" : "انتشار محصول";
    const toggle = h("button", { type: "button", class: "btn ghost small" }, action);
    toggle.addEventListener("click", async () => {
      const ok = await confirmAction(action, published ? "محصول از فروشگاه برداشته می‌شود."
        : "مشخصات محصول در فهرست فروشگاه نمایش داده می‌شود.", action);
      if (!ok || !list.isConnected) return;
      await busy(toggle, async () => {
        await api(published ? "DELETE" : "POST", `${ADMIN}/${encodeURIComponent(item.id)}/publish`);
        if (list.isConnected) await load(page);
      });
    });
    return h("div", { class: "row" }, chip(published ? "منتشرشده" : "پیش‌نویس", published ? "ok" : ""),
      !published && h("button", { type: "button", class: "btn ghost small", onclick: () => draft(item) }, "ویرایش"), toggle);
  }

  const load = listingPanel(list, ADMIN, (item, page) => product(item, controls(item, page)));
  reset.addEventListener("click", () => draft());
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = editing;
    const payload = { title: title.value.trim(), description: description.value.trim(), seller_name: seller.value.trim(),
      kind: kind.value, price_rial: price.value === "" ? null : Number(price.value), sponsored: sponsor.checked };
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${ADMIN}/${encodeURIComponent(id)}` : ADMIN, payload);
      if (!list.isConnected) return;
      draft();
      editor.open = false;
      caption.focus();
      await load(1);
    });
  });
  await load(1);
}

export const marketplaceTab = { id: "marketplace", label: "فروشگاه",
  render: (view, { me }) => me.role === "admin" ? renderAdministration(view) : renderCatalog(view) };
