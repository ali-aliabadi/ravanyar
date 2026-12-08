import { api, busy, chip, confirmAction, fa, faDate, field, h } from "./lib.js";
import { renderLearningPacks } from "./learning-packs.js";
import { addToCart, renderMarketplaceCart } from "./marketplace-cart.js";

const PATH = "/marketplace";
const ADMIN = `/admin${PATH}`;
const SERVICES = "/professional-services";
const PAGE_SIZE = 20;
const KINDS = { book: "کتاب", course: "دورهٔ آموزشی", tool: "ابزار آموزشی" };
const SERVICE_KINDS = { legal: "حقوقی", financial: "مالی", practice: "کسب‌وکار درمانگر", family: "خدمات مکمل خانواده" };
const REVIEW_SOURCES = { "": "ثبت نشده", website: "وب‌سایت ارائه‌دهنده", registry: "فهرست عمومی حرفه‌ای" };
const options = (labels) => Object.entries(labels).map(([value, label]) => h("option", { value }, label));
const learningLink = (admin) => h("a", { class: "btn ghost small", href: "#marketplace/learning-packs" },
  admin ? "مدیریت بسته‌های آموزشی" : "آموزش روان‌یار");

function product(item, controls) {
  return h("article", { class: "card stack" }, h("div", { class: "row" },
    h("h2", { class: "grow", dir: "auto" }, item.title), item.sponsored && chip("تبلیغ", "warn")),
  h("p", { class: "exercise-text", dir: "auto" }, item.description),
  h("div", { class: "row" }, chip(KINDS[item.kind] ?? SERVICE_KINDS[item.kind]), h("small", { dir: "auto" }, item.seller_name),
    item.price_rial !== null && h("strong", {}, item.price_rial === 0 ? "رایگان"
      : `${fa(item.price_rial.toLocaleString("fa-IR"))} ریال`)),
  item.provider_url && h("div", {}, h("a", { class: "btn ghost small", href: item.provider_url,
    target: "_blank", rel: "noopener noreferrer" }, "وب‌سایت ارائه‌دهنده")),
  item.provider_reviewed_at && h("small", { class: "muted" },
    "بازبینی اطلاعات فهرست در ", h("time", { datetime: item.provider_reviewed_at }, faDate(item.provider_reviewed_at))),
  item.quality_reviewed_at && h("small", { class: "muted" },
    "بازبینی کیفیت معرفی محصول در ", h("time", { datetime: item.quality_reviewed_at }, faDate(item.quality_reviewed_at))),
  controls);
}

function listingPanel(list, path, render) {
  let latest = 0;
  return async function load(page, filters = {}) {
    const request = ++latest;
    const query = new URLSearchParams({ ...filters, page: String(page) });
    const { items, count } = await api("GET", `${path}?${query}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, text) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target, filters)) }, text);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((item) => render(item, page)))
      : h("p", { class: "muted" }, "هنوز محصولی در این فهرست نیست."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  };
}

async function renderCatalog(view, client) {
  const services = location.hash === "#marketplace/services";
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const kind = h("select", {}, h("option", { value: "" }, "همهٔ گروه‌ها"), options(services ? SERVICE_KINDS : KINDS));
  const load = listingPanel(list, services ? SERVICES : PATH, (item) => product(item,
    services ? item.provider_listing_revision && providerReport(item) : client && addToCart(item.id)));
  kind.addEventListener("change", () => busy(kind, () => load(1, kind.value ? { kind: kind.value } : {})));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, services ? "خدمات حرفه‌ای و خانواده" : "فروشگاه روان‌یار"),
    h("a", { class: "btn ghost small", href: services ? "#marketplace" : "#marketplace/services" },
      services ? "بازگشت به فروشگاه" : "خدمات حرفه‌ای و خانواده"), learningLink(false),
    !services && client && h("a", { class: "btn ghost small", href: "#marketplace/cart" }, "سبد خرید")),
    h("div", { class: "card" }, field(services ? "نوع خدمت" : "نوع محصول", kind)), list);
  await load(1);
}

function providerReport(item) {
  const path = `${SERVICES}/${encodeURIComponent(item.id)}/report`;
  const summary = h("summary", {}, "گزارش اطلاعات قدیمی");
  const body = h("div", { class: "stack" });
  const panel = h("details", {}, summary, body);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    body.replaceChildren();
    if (!panel.open) return;
    busy(summary, async () => {
      const state = await api("GET", path);
      if (request !== latest || !panel.isConnected) return;
      if (state.revision !== item.provider_listing_revision) {
        body.append(h("p", {}, "اطلاعات به‌روز شده است. فهرست را دوباره بارگیری کنید."));
        return;
      }
      const label = () => state.flagged ? "پس گرفتن گزارش" : "ارسال گزارش";
      const flag = h("button", { type: "button", class: "btn ghost small", onclick: () => busy(flag, async () => {
        await api("PUT", path, { revision: state.revision, flagged: !state.flagged });
        state.flagged = !state.flagged;
        flag.textContent = label();
      }) }, label());
      body.append(h("small", {}, "گزارش فقط برای بررسی اطلاعات فهرست به مدیران می‌رسد."), flag);
    });
  });
  return panel;
}

function providerReview(item, refresh) {
  const path = `${ADMIN}/${encodeURIComponent(item.id)}/provider-review`;
  const source = h("select", {}, options(REVIEW_SOURCES));
  source.value = item.provider_review_source;
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ بازبینی");
  const form = h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    busy(save, async () => {
      await api("PUT", path, { revision: item.provider_review_revision, source: source.value || null });
      if (form.isConnected) await refresh();
    });
  } }, field("منبع بررسی اطلاعات عمومی", source,
    "با انتخاب «ثبت نشده»، تاریخ بازبینی از فهرست برداشته می‌شود."), save);
  return h("details", {}, h("summary", {}, "بازبینی اطلاعات ارائه‌دهنده"), form);
}

function qualityReview(item, refresh) {
  const reviewed = Boolean(item.quality_reviewed_at);
  const path = `${ADMIN}/${encodeURIComponent(item.id)}/quality-review`;
  const control = h("button", { type: "button", class: "btn ghost small",
    onclick: () => busy(control, async () => {
      await api("PUT", path, { revision: item.quality_review_revision, reviewed: !reviewed });
      if (control.isConnected) await refresh();
    }) }, reviewed ? "حذف بازبینی کیفیت" : "ثبت بازبینی کیفیت");
  return h("details", {}, h("summary", {}, "بازبینی کیفیت معرفی محصول"),
    h("p", {}, "پیش از ثبت، صحت اطلاعات، روشنی توضیحات و هدف آموزشی محصول را بررسی کنید."),
    control);
}

async function renderAdministration(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const title = h("input", { type: "text", maxlength: 120, required: true, dir: "auto" });
  const seller = h("input", { type: "text", maxlength: 80, required: true, dir: "auto" });
  const description = h("textarea", { rows: 3, maxlength: 1600, required: true, dir: "auto" });
  const price = h("input", { type: "number", min: 0, max: 1000000000000 });
  const kind = h("select", {}, h("optgroup", { label: "محصولات" }, options(KINDS)),
    h("optgroup", { label: "خدمات" }, options(SERVICE_KINDS)));
  const provider = h("input", { type: "url", maxlength: 2048, dir: "ltr", placeholder: "https://" });
  const providerField = field("وب‌سایت عمومی ارائه‌دهنده", provider);
  providerField.hidden = true;
  const sponsor = h("input", { type: "checkbox" });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const reset = h("button", { type: "button", class: "btn ghost small" }, "محصول تازه");
  const caption = h("summary", {}, "محصول تازه");
  const form = h("form", { class: "stack" }, field("نام محصول", title), field("توضیح", description),
    field("نام عمومی فروشنده یا ارائه‌دهنده", seller), field("گروه فهرست", kind), providerField, field("قیمت (ریال)", price),
    h("div", { class: "checks" }, h("label", {}, sponsor, "محصول تبلیغاتی")), h("div", { class: "row" }, save, reset));
  const editor = h("details", { class: "card" }, caption, form);
  const reportsOnly = h("input", { type: "checkbox" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مدیریت فروشگاه"), learningLink(true)), editor,
    h("div", { class: "checks" }, h("label", {}, reportsOnly, "فقط موارد گزارش‌شده")), list);
  let editing = "";

  function syncProvider() {
    provider.required = Object.hasOwn(SERVICE_KINDS, kind.value);
    providerField.hidden = !provider.required;
    provider.disabled = !provider.required;
  }
  kind.addEventListener("change", syncProvider);
  syncProvider();

  function draft(item) {
    editing = item?.id ?? "";
    title.value = item?.title ?? "";
    description.value = item?.description ?? "";
    seller.value = item?.seller_name ?? "";
    kind.value = item?.kind ?? "book";
    provider.value = item?.provider_url ?? "";
    syncProvider();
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
        if (list.isConnected) await refresh(page);
      });
    });
    return h("div", { class: "stack" }, h("div", { class: "row" },
      chip(published ? "منتشرشده" : "پیش‌نویس", published ? "ok" : ""),
      !published && h("button", { type: "button", class: "btn ghost small", onclick: () => draft(item) }, "ویرایش"), toggle),
    item.provider_review_revision && providerReview(item, () => refresh(page)),
    item.quality_review_revision && qualityReview(item, () => refresh(page)),
    item.provider_report_count > 0 && h("div", { class: "row" },
      chip(`${fa(item.provider_report_count)} گزارش`, "warn"), h("button", { type: "button", class: "btn ghost small",
        onclick: async (event) => {
          const button = event.currentTarget;
          if (!await confirmAction("رسیدگی به گزارش‌ها", "نشانه‌های گزارش این فهرست پاک می‌شوند.", "ثبت رسیدگی")
              || !button.isConnected) return;
          await busy(button, async () => {
            await api("DELETE", `${ADMIN}/${encodeURIComponent(item.id)}/provider-reports`,
              { revision: item.provider_review_revision });
            if (list.isConnected) await refresh(page);
          });
        } }, "رسیدگی به گزارش‌ها")));
  }

  const load = listingPanel(list, ADMIN, (item, page) => product(item, controls(item, page)));
  const refresh = (page) => load(page, reportsOnly.checked ? { reports_only: true } : {});
  reportsOnly.addEventListener("change", () => busy(reportsOnly, () => refresh(1)));
  reset.addEventListener("click", () => draft());
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = editing;
    const payload = { title: title.value.trim(), description: description.value.trim(), seller_name: seller.value.trim(),
      kind: kind.value, price_rial: price.value === "" ? null : Number(price.value), sponsored: sponsor.checked,
      provider_url: provider.required ? provider.value.trim() : null };
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${ADMIN}/${encodeURIComponent(id)}` : ADMIN, payload);
      if (!list.isConnected) return;
      draft();
      editor.open = false;
      caption.focus();
      await refresh(1);
    });
  });
  await load(1);
}

export const marketplaceTab = { id: "marketplace", label: "فروشگاه", render(view, { me, paymentSandbox }) {
  const admin = me.role === "admin";
  const client = me.role === "client";
  const page = location.hash.split("/")[1];
  if (page === "learning-packs") return renderLearningPacks(view, admin, paymentSandbox);
  if (client && page === "cart") return renderMarketplaceCart(view);
  return admin ? renderAdministration(view) : renderCatalog(view, client);
} };
