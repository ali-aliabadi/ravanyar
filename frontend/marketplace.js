import { api, busy, chip, confirmAction, fa, faDate, field, h } from "./lib.js";
import { renderLearningPacks } from "./learning-packs.js";
import { addToCart, renderMarketplaceCart } from "./marketplace-cart.js";
import { DELIVERY, renderMarketplaceDelivery } from "./marketplace-delivery.js";
import { listingPanel } from "./catalog-listing.js";
import { renderCatalogSellers, sellerAssignment } from "./catalog-sellers.js";
import { CONTACT_MODES, KINDS, SERVICE_KINDS, SERVICE_MODES, product } from "./catalog-product.js";
import { renderOrderDrafts, renderOrderReceipt } from "./marketplace-orders.js";
import { renderServiceShortlist, saveService } from "./service-shortlist.js";

const PATH = "/marketplace";
const ADMIN = `/admin${PATH}`;
const SERVICES = "/professional-services";
const SPONSORED_PREFERENCE = "/me/marketplace-sponsored-topic";
const REVIEW_SOURCES = { "": "ثبت نشده", website: "وب‌سایت ارائه‌دهنده", registry: "فهرست عمومی حرفه‌ای" };
const SPONSOR_TOPICS = { parenting: "فرزندپروری", communication: "ارتباط و گفت‌وگو",
  education: "آموزش و یادگیری", work: "محیط کار" };
const PERMISSION_BASES = { "": "ثبت نشده", publisher_terms: "شرایط ناشر", distributor_terms: "شرایط توزیع‌کننده" };
const options = (labels) => Object.entries(labels).map(([value, label]) => h("option", { value }, label));
const learningLink = (admin) => h("a", { class: "btn ghost small", href: "#marketplace/learning-packs" },
  admin ? "مدیریت بسته‌های آموزشی" : "آموزش روان‌یار");

const sellerLink = (admin) => h("a", { class: "btn ghost small", href: "#marketplace/sellers" },
  admin ? "مدیریت صفحه‌های فروشندگان" : "ناشران و فروشندگان");

async function renderCatalog(view, client) {
  const services = location.hash === "#marketplace/services";
  const sponsored = location.hash === "#marketplace/sponsored";
  const baseFilters = services ? {} : { sponsored: String(sponsored) };
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const kind = h("select", {}, h("option", { value: "" }, "همهٔ گروه‌ها"), options(services ? SERVICE_KINDS : KINDS));
  const mode = h("select", {}, h("option", { value: "" }, "همهٔ شیوه‌ها"), options(CONTACT_MODES));
  const area = services && h("select", {}, h("option", { value: "" }, "همهٔ محدوده‌ها"));
  const areaField = area && field("محدودهٔ ارائهٔ خدمت", area);
  if (areaField) areaField.hidden = true;
  const availableAreas = services ? api("GET", `${SERVICES}/areas`).catch(() => []) : null;
  const topic = sponsored && h("select", { disabled: client },
    h("option", { value: "" }, "همهٔ موضوع‌ها"), options(SPONSOR_TOPICS));
  const saveTopic = h("button", { type: "button", class: "btn ghost small", disabled: true }, "ذخیرهٔ موضوع");
  const clearTopic = h("button", { type: "button", class: "btn ghost small", hidden: true }, "پاک کردن موضوع ذخیره‌شده");
  const preferences = sponsored && client && h("div", { class: "row", hidden: true }, saveTopic, clearTopic);
  let savedTopic = "";
  let savingTopic = false;
  const load = listingPanel(list, services ? SERVICES : PATH, (item) => product(item,
    services ? item.provider_listing_revision && h("div", { class: "stack" }, saveService(item), providerReport(item))
      : client && addToCart(item.id), !services), services ? "خدمتی با این فیلترها پیدا نشد." : undefined);
  function query() {
    const filters = { ...baseFilters };
    if (kind.value) filters.kind = kind.value;
    if (services && mode.value) filters.mode = mode.value;
    if (area?.value) filters.area = area.value;
    if (topic && topic.value) filters.sponsor_topic = topic.value;
    return filters;
  }
  function syncPreferenceControls() {
    if (!preferences) return;
    saveTopic.disabled = savingTopic || !topic.value || topic.value === savedTopic;
    clearTopic.disabled = savingTopic;
    clearTopic.hidden = !savedTopic;
  }
  function filter(event) {
    syncPreferenceControls();
    busy(event.currentTarget, () => load(1, query()));
  }
  function persistTopic(value) {
    if (savingTopic) return;
    savingTopic = true;
    syncPreferenceControls();
    busy(null, async () => {
      try {
        await api("PUT", SPONSORED_PREFERENCE, { sponsor_topic: value });
        if (!list.isConnected) return;
        savedTopic = value;
        if (!value) {
          topic.value = "";
          await load(1, query());
        }
      } finally {
        savingTopic = false;
        syncPreferenceControls();
      }
    });
  }
  kind.addEventListener("change", filter);
  mode.addEventListener("change", filter);
  if (area) area.addEventListener("change", filter);
  if (topic) topic.addEventListener("change", filter);
  if (preferences) {
    saveTopic.addEventListener("click", () => persistTopic(topic.value));
    clearTopic.addEventListener("click", () => persistTopic(""));
  }
  const title = services ? "خدمات حرفه‌ای و خانواده" : sponsored ? "محصولات تبلیغاتی" : "فروشگاه روان‌یار";
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, title),
    services || sponsored
      ? h("a", { class: "btn ghost small", href: "#marketplace" }, "بازگشت به فروشگاه")
      : h("a", { class: "btn ghost small", href: "#marketplace/services" }, "خدمات حرفه‌ای و خانواده"),
    !services && !sponsored && h("a", { class: "btn ghost small", href: "#marketplace/sponsored" }, "محصولات تبلیغاتی"),
    learningLink(false), !services && sellerLink(false),
    services && h("a", { class: "btn ghost small", href: "#marketplace/services/saved" }, "خدمات ذخیره‌شده"),
    !services && client && h("a", { class: "btn ghost small", href: "#marketplace/cart" }, "سبد خرید")),
    h("div", { class: services || topic ? "card explore-filters" : "card" }, field(services ? "نوع خدمت" : "نوع محصول", kind),
      services && field("شیوهٔ دریافت خدمت", mode), areaField,
      topic && field("موضوع محصول تبلیغاتی", topic), preferences), list);
  if (preferences) {
    const current = await api("GET", SPONSORED_PREFERENCE).catch(() => null);
    if (!list.isConnected) return;
    topic.disabled = false;
    if (current) {
      savedTopic = current.sponsor_topic;
      topic.value = savedTopic;
      preferences.hidden = false;
      syncPreferenceControls();
    }
  }
  const initial = load(1, query());
  if (availableAreas) {
    const choices = await availableAreas;
    if (area.isConnected && choices.length) {
      area.append(...choices.map((value) => h("option", { value, dir: "auto" }, value)));
      areaField.hidden = false;
    }
  }
  await initial;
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

function salePermission(item, refresh) {
  const basis = h("select", {}, options(PERMISSION_BASES));
  basis.value = item.sale_permission_basis;
  const source = h("input", { type: "url", dir: "ltr", maxlength: 2048,
    disabled: !basis.value, required: Boolean(basis.value) });
  source.value = item.sale_permission_source;
  basis.addEventListener("change", () => {
    source.disabled = !basis.value;
    source.required = Boolean(basis.value);
  });
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ثبت بررسی مجوز عرضه");
  const form = h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    busy(save, async () => {
      await api("PUT", `${ADMIN}/${encodeURIComponent(item.id)}/sale-permission`, {
        revision: item.quality_review_revision, basis: basis.value || null,
        source: basis.value ? source.value.trim() : null,
      });
      if (form.isConnected) await refresh();
    });
  } }, field("مبنای مجوز عرضه", basis), field("نشانی عمومی شرایط عرضه", source), save);
  return h("details", {}, h("summary", {}, item.sale_permission_reviewed_at
    ? `مجوز عرضه بررسی شد · ${faDate(item.sale_permission_reviewed_at)}` : "ثبت وضعیت مجوز عرضه"),
  item.sale_permission_source && h("a", { href: item.sale_permission_source, target: "_blank",
    rel: "noopener noreferrer" }, "شرایط ثبت‌شدهٔ عرضه"), form);
}

function providerCredentialCheck(item, refresh) {
  const checked = Boolean(item.provider_credential_checked_at);
  const label = checked ? "برداشتن بررسی صلاحیت" : "ثبت بررسی صلاحیت";
  const button = h("button", { type: "button", class: "btn ghost small", onclick: async () => {
    const message = checked ? "تاریخ بررسی صلاحیت از فهرست برداشته می‌شود."
      : `تأیید می‌کنید که صلاحیت حرفه‌ای ${item.seller_name} برای این خدمت را در مرجع عمومی بررسی کرده‌اید؟`;
    if (!await confirmAction(label, message, label) || !button.isConnected) return;
    await busy(button, async () => {
      await api("PUT", `${ADMIN}/${encodeURIComponent(item.id)}/provider-credential-check`,
        { revision: item.provider_review_revision, checked: !checked });
      if (button.isConnected) await refresh();
    });
  } }, label);
  return h("details", {}, h("summary", {}, "بررسی صلاحیت حرفه‌ای"), button);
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
  const mode = h("select", {}, h("option", { value: "" }, "مشخص نشده"), options(SERVICE_MODES));
  const area = h("input", { type: "text", maxlength: 100, dir: "auto" });
  const serviceFields = h("fieldset", { class: "stack" }, h("legend", {}, "اطلاعات عمومی خدمت"),
    field("وب‌سایت عمومی ارائه‌دهنده", provider), field("شیوهٔ دریافت خدمت", mode),
    field("محدودهٔ ارائهٔ خدمت", area));
  const sponsor = h("input", { type: "checkbox" });
  const sponsorTopic = h("select", {}, h("option", { value: "" }, "بدون موضوع"), options(SPONSOR_TOPICS));
  const topicField = field("موضوع محصول تبلیغاتی", sponsorTopic);
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const reset = h("button", { type: "button", class: "btn ghost small" }, "محصول تازه");
  const caption = h("summary", {}, "محصول تازه");
  const form = h("form", { class: "stack" }, field("نام محصول", title), field("توضیح", description),
    field("نام عمومی فروشنده یا ارائه‌دهنده", seller), field("گروه فهرست", kind), serviceFields, field("قیمت (ریال)", price),
    h("div", { class: "checks" }, h("label", {}, sponsor, "محصول تبلیغاتی")), topicField,
    h("div", { class: "row" }, save, reset));
  const editor = h("details", { class: "card" }, caption, form);
  const reportsOnly = h("input", { type: "checkbox" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مدیریت فروشگاه"), learningLink(true),
    sellerLink(true), h("a", { class: "btn ghost small", href: DELIVERY }, "پیگیری تحویل آزمایشی")), editor,
    h("div", { class: "checks" }, h("label", {}, reportsOnly, "فقط موارد گزارش‌شده")), list);
  let editing = "";

  function syncProvider() {
    provider.required = Object.hasOwn(SERVICE_KINDS, kind.value);
    serviceFields.hidden = !provider.required;
    serviceFields.disabled = !provider.required;
    sponsorTopic.disabled = topicField.hidden = provider.required || !sponsor.checked;
  }
  kind.addEventListener("change", syncProvider);
  sponsor.addEventListener("change", syncProvider);
  syncProvider();

  function draft(item) {
    editing = item?.id ?? "";
    title.value = item?.title ?? "";
    description.value = item?.description ?? "";
    seller.value = item?.seller_name ?? "";
    kind.value = item?.kind ?? "book";
    provider.value = item?.provider_url ?? "";
    mode.value = item?.service_mode ?? "";
    area.value = item?.service_area ?? "";
    price.value = item?.price_rial ?? "";
    sponsor.checked = Boolean(item?.sponsored);
    sponsorTopic.value = item?.sponsor_topic ?? "";
    syncProvider();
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
    item.provider_review_revision && providerCredentialCheck(item, () => refresh(page)),
    item.quality_review_revision && qualityReview(item, () => refresh(page)),
    item.quality_review_revision && salePermission(item, () => refresh(page)),
    !published && !item.provider_review_revision && sellerAssignment(item, () => refresh(page)),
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
      sponsor_topic: sponsorTopic.disabled ? "" : sponsorTopic.value,
      provider_url: provider.required ? provider.value.trim() : null,
      service_mode: provider.required ? mode.value : "", service_area: provider.required ? area.value.trim() : "" };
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

export const marketplaceTab = { id: "marketplace", label: "فروشگاه", render(view, { me, paymentSandbox, paymentLiveVerification }) {
  const admin = me.role === "admin";
  const client = me.role === "client";
  const [, page, identity, payment, source] = location.hash.split("/");
  if (admin && page === "delivery") return renderMarketplaceDelivery(view);
  if (page === "learning-packs") return renderLearningPacks(view, {
    admin, client, therapist: me.role === "therapist",
    sandbox: paymentSandbox, liveVerification: paymentLiveVerification,
  });
  if (client && page === "cart") return renderMarketplaceCart(view);
  if (client && page === "orders") {
    const live = identity === "live-payment";
    if ((live || identity === "payment") && payment) {
      return renderOrderReceipt(view, payment, { live, enabled: live || paymentSandbox, fromGateway: source === "return" });
    }
    return renderOrderDrafts(view, identity, paymentSandbox);
  }
  if (page === "sellers") return renderCatalogSellers(view, { admin, client, identity });
  if (!admin && page === "services" && identity === "saved") return renderServiceShortlist(view);
  return admin ? renderAdministration(view) : renderCatalog(view, client);
} };
