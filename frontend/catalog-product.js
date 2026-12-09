import { chip, fa, faDate, h } from "./lib.js";

export const KINDS = { book: "کتاب", course: "دورهٔ آموزشی", tool: "ابزار آموزشی" };
export const SERVICE_KINDS = { legal: "حقوقی", financial: "مالی", practice: "کسب‌وکار درمانگر",
  family: "خدمات مکمل خانواده", insurance: "بیمه", room: "اجارهٔ اتاق مشاوره", opportunity: "فرصت همکاری حرفه‌ای" };
export const CONTACT_MODES = { online: "غیرحضوری", in_person: "حضوری" };
export const SERVICE_MODES = { ...CONTACT_MODES, both: "حضوری و غیرحضوری" };

export function product(item, controls, linkSeller = false) {
  return h("article", { class: "card stack" }, h("div", { class: "row" },
    h("h2", { class: "grow", dir: "auto" }, item.title), item.sponsored && chip("تبلیغ", "warn")),
  h("p", { class: "exercise-text", dir: "auto" }, item.description),
  h("div", { class: "row" }, chip(KINDS[item.kind] ?? SERVICE_KINDS[item.kind]), h("small", { dir: "auto" }, item.seller_name),
    item.price_rial !== null && h("strong", {}, item.price_rial === 0 ? "رایگان"
      : `${fa(item.price_rial.toLocaleString("fa-IR"))} ریال`)),
  item.provider_url && h("div", {}, h("a", { class: "btn ghost small", href: item.provider_url,
    target: "_blank", rel: "noopener noreferrer" }, "وب‌سایت ارائه‌دهنده")),
  (item.service_mode || item.service_area) && h("div", { class: "row" },
    item.service_mode && chip(SERVICE_MODES[item.service_mode]),
    item.service_area && h("small", { dir: "auto" }, item.service_area)),
  item.provider_reviewed_at && h("small", { class: "muted" },
    "بازبینی اطلاعات فهرست در ", h("time", { datetime: item.provider_reviewed_at }, faDate(item.provider_reviewed_at))),
  item.provider_credential_checked_at && h("small", { class: "muted" },
    "صلاحیت حرفه‌ای در مرجع عمومی بررسی شد · ",
    h("time", { datetime: item.provider_credential_checked_at }, faDate(item.provider_credential_checked_at))),
  item.quality_reviewed_at && h("small", { class: "muted" },
    "بازبینی کیفیت معرفی محصول در ", h("time", { datetime: item.quality_reviewed_at }, faDate(item.quality_reviewed_at))),
  linkSeller && item.seller_profile_id && h("a", { class: "btn ghost small",
    href: `#marketplace/sellers/${encodeURIComponent(item.seller_profile_id)}` }, "صفحهٔ فروشنده"),
  controls);
}
