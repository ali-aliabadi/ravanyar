import { api, busy, fa, faDateTime, h } from "./lib.js";

const APPOINTMENTS = "/admin/payment-reviews";
const SECTIONS = [
  ["", "نوبت‌ها", APPOINTMENTS],
  ["/packs", "بسته‌های آموزشی", "/admin/learning-pack-payment-reviews"],
  ["/workshops", "کارگاه‌ها", "/admin/workshop-payment-reviews"],
  ["/marketplace", "فروشگاه", "/admin/marketplace-payment-reviews"],
];
const PAGE_SIZE = 20;

async function renderReviews(view) {
  const section = SECTIONS.find(([suffix]) => location.hash === `#payment-reviews${suffix}`) ?? SECTIONS[0];
  const path = section[2];
  const body = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, path === APPOINTMENTS ? "بررسی پرداخت نوبت" : "بررسی پرداخت آزمایشی"),
    h("div", { class: "row" }, SECTIONS.map(([suffix, label, endpoint]) => h("a", {
      class: `btn ${path === endpoint ? "primary" : "ghost"} small`, href: `#payment-reviews${suffix}`,
      "aria-current": path === endpoint ? "page" : undefined,
    }, label)))), body);
  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (request !== latest || !body.isConnected) return;
    if (page > 1 && !items.length) return load(page - 1);
    const rows = items.map((item) => {
      const button = h("button", { type: "button", class: "btn ghost small" }, "ثبت بررسی");
      button.addEventListener("click", () => busy(button, async () => {
        await api("POST", `${path}/${encodeURIComponent(item.id)}`);
        if (body.isConnected) await load(page);
      }));
      return h("li", {}, h("div", { class: "meta" },
        path === APPOINTMENTS && h("strong", {}, `${fa(item.amount.toLocaleString("fa-IR"))} ریال`),
        path === APPOINTMENTS && h("small", {}, item.gateway_mode === "live" ? "پرداخت واقعی" : "پرداخت آزمایشی"),
        item.verified_at && h("small", {}, faDateTime(item.verified_at)),
        h("code", { dir: "ltr" }, item.id)), button);
    });
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    body.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "پرداختی در انتظار بررسی نیست."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load(1);
}

export const paymentReviewTab = { id: "payment-reviews", label: "بررسی پرداخت", render: renderReviews };
