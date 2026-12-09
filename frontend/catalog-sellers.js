import { api, busy, chip, confirmAction, fa, field, h } from "./lib.js";
import { listingPanel } from "./catalog-listing.js";
import { product } from "./catalog-product.js";
import { addToCart, priceLabel } from "./marketplace-cart.js";

const MARKETPLACE = "/marketplace";
const PATH = `${MARKETPLACE}/sellers`;
const EDITOR = `/admin${PATH}`;
const KINDS = { publisher: "ناشر", educator: "مدرس", clinic: "مرکز درمانی", vendor: "فروشنده" };
const options = () => Object.entries(KINDS).map(([value, name]) => h("option", { value }, name));
const back = (path, title) => h("a", { class: "btn ghost small", href: path }, title);
const empty = "هنوز صفحه‌ای در این فهرست نیست.";
const sellerLink = (id) => back(`#marketplace/sellers/${encodeURIComponent(id)}`, "دیدن صفحه");

function card(item, action) {
  return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, item.name),
    h("p", { class: "exercise-text", dir: "auto" }, item.description),
    h("div", { class: "row" }, chip(KINDS[item.kind]), action));
}

async function profile(view, identity, client) {
  const header = h("div", { class: "hero" }, back("#marketplace/sellers", "بازگشت به فهرست فروشندگان"));
  const content = h("article", { class: "card stack" });
  const products = h("div", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(header, content, h("section", { class: "stack" },
    h("h2", {}, "محصولات فروشنده"), products));
  const item = await api("GET", `${PATH}/${encodeURIComponent(identity)}`);
  if (!content.isConnected) return;
  header.prepend(h("h1", { dir: "auto" }, item.name));
  content.append(h("div", { class: "row" }, chip(KINDS[item.kind])),
    h("p", { class: "exercise-text", dir: "auto" }, item.description));
  const load = listingPanel(products, MARKETPLACE, (entry) => product(entry, client && addToCart(entry.id)));
  await load(1, { seller: item.id });
}

async function publicDirectory(view) {
  const results = h("section", { class: "stack", "aria-live": "polite" });
  const kind = h("select", {}, h("option", { value: "" }, "همهٔ گروه‌ها"), options());
  const load = listingPanel(results, PATH, (item) => card(item, sellerLink(item.id)), empty);
  kind.addEventListener("change", () => busy(kind, () => load(1, kind.value ? { kind: kind.value } : {})));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "ناشران و فروشندگان"),
    back("#marketplace", "بازگشت به فروشگاه")),
    h("div", { class: "card" }, field("گروه فروشنده", kind)), results);
  await load(1);
}

function commissionPreview(identity) {
  const rate = h("input", { type: "number", min: 0, max: 100, step: 0.01,
    inputmode: "decimal", required: true });
  const submit = h("button", { class: "btn ghost small", type: "submit" }, "محاسبهٔ سهم‌ها");
  const result = h("div", { class: "stack", role: "status" });
  const form = h("form", { class: "stack" }, h("div", { class: "row" },
    field("درصد فرضی کمیسیون", rate), submit), result);
  rate.addEventListener("input", () => result.replaceChildren());
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const selected = rate.value;
    const bps = Math.round(rate.valueAsNumber * 100);
    busy(submit, async () => {
      const split = await api("GET", `${EDITOR}/${encodeURIComponent(identity)}/demo-commission?basis_points=${bps}`);
      if (!form.isConnected || rate.value !== selected) return;
      const money = (value) => `${fa(BigInt(value).toLocaleString("fa-IR"))} ریال`;
      result.replaceChildren(h("small", {}, `جمع اقلام آزمایشی: ${money(split.subtotal_rial)}`),
        h("small", {}, `سهم آزمایشی روان‌یار: ${money(split.platform_rial)}`),
        h("small", {}, `سهم آزمایشی فروشنده: ${money(split.seller_rial)}`));
    });
  });
  return h("details", {}, h("summary", {}, "برآورد آزمایشی کمیسیون"), form);
}

async function administration(view) {
  const results = h("section", { class: "stack", "aria-live": "polite" });
  const name = h("input", { type: "text", required: true, maxlength: 100, dir: "auto" });
  const description = h("textarea", { required: true, maxlength: 1600, rows: 4, dir: "auto" });
  const kind = h("select", {}, options());
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ صفحه");
  const reset = h("button", { class: "btn ghost small", type: "button" }, "صفحهٔ تازه");
  const caption = h("summary", {}, "صفحهٔ تازه");
  const form = h("form", { class: "stack" },
    field("نام تجاری عمومی", name),
    field("معرفی عمومی", description, "اطلاعاتی را وارد کنید که برای انتشار عمومی آماده‌اند."),
    field("گروه فروشنده", kind), h("div", { class: "row" }, save, reset));
  const editor = h("details", { class: "card" }, caption, form);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مدیریت صفحه‌های فروشندگان"),
    back("#marketplace", "بازگشت به مدیریت فروشگاه")), editor, results);
  let editing = null;

  function draft(item) {
    editing = item?.id ?? null;
    name.value = item?.name ?? "";
    description.value = item?.description ?? "";
    kind.value = item?.kind ?? "publisher";
    caption.textContent = item ? "ویرایش صفحه" : "صفحهٔ تازه";
    editor.open = true;
    name.focus();
  }

  function controls(item, page) {
    const active = Boolean(item.published_at);
    const label = active ? "برداشتن صفحه از فهرست" : "انتشار صفحه";
    const publication = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
      if (!await confirmAction(label, active ? "صفحهٔ فروشنده از فهرست عمومی برداشته می‌شود."
        : "نام، گروه و معرفی فروشنده در فهرست فروشگاه نمایش داده می‌شوند.", label) || !publication.isConnected) return;
      await busy(publication, async () => {
        await api(active ? "DELETE" : "POST", `${EDITOR}/${encodeURIComponent(item.id)}/publish`);
        if (results.isConnected) await load(page);
      });
    } }, label);
    const edit = h("button", { class: "btn ghost small", type: "button", onclick: () => draft(item) }, "ویرایش");
    return h("div", { class: "row" }, chip(active ? "منتشرشده" : "پیش‌نویس", active ? "ok" : ""),
      active ? sellerLink(item.id) : edit, publication);
  }

  const load = listingPanel(results, EDITOR, (item, page) => card(item, h("div", { class: "stack" },
    h("div", { class: "row" },
      h("small", {}, `محصول منتشرشده: ${fa(item.published_product_count)}`),
      h("small", {}, `پیش‌نویس: ${fa(item.draft_product_count)}`),
      h("small", {}, `بازبینی‌شده: ${fa(item.reviewed_product_count)}`),
      h("small", {}, `تبلیغاتی: ${fa(item.sponsored_product_count)}`)),
    item.demo_activity && h("div", { class: "row" },
      h("small", {}, `سفارش‌های آزمایشی فعال: ${fa(item.demo_activity.order_count)}`),
      h("small", {}, `جمع اقلام آزمایشی: ${priceLabel(item.demo_activity.subtotal_rial)}`)),
    item.demo_activity && commissionPreview(item.id),
    controls(item, page))), empty);
  reset.addEventListener("click", () => draft());
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = editing;
    const payload = { name: name.value.trim(), description: description.value.trim(), kind: kind.value };
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${EDITOR}/${encodeURIComponent(id)}` : EDITOR, payload);
      if (!editor.isConnected) return;
      draft();
      editor.open = false;
      caption.focus();
      await load(1);
    });
  });
  await load(1);
}

export function sellerAssignment(item, refresh) {
  const summary = h("summary", {}, "پیوند صفحهٔ فروشنده");
  const panel = h("details", {}, summary);
  const path = `/admin${MARKETPLACE}/${encodeURIComponent(item.id)}/seller`;
  const assign = (id, label) => h("button", { class: "btn ghost small", type: "button",
    onclick: (event) => busy(event.currentTarget, async () => {
      await api("PUT", path, { seller_profile_id: id });
      if (panel.isConnected) await refresh();
    }),
  }, label);
  const list = h("div", { class: "stack", "aria-live": "polite" });
  panel.append(h("div", { class: "stack" }, item.seller_profile_id && assign(null, "حذف پیوند فروشنده"), list));
  const load = listingPanel(list, PATH, (seller) => card(seller, seller.id === item.seller_profile_id
    ? chip("متصل به محصول", "ok") : assign(seller.id, "پیوند به این صفحه")), empty);
  panel.addEventListener("toggle", () => { if (panel.open) busy(summary, () => load(1)); });
  return panel;
}

export async function renderCatalogSellers(view, { admin, client, identity }) {
  if (identity) return profile(view, identity, client);
  return admin ? administration(view) : publicDirectory(view);
}
