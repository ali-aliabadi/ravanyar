import { api, busy, fa, faDateTime, h } from "./lib.js";

const APPOINTMENTS = "/admin/payment-reviews";
const LEARNING = "/admin/learning-pack-payment-reviews";
const PAGE_SIZE = 20;

async function renderReviews(view) {
  const learning = location.hash.split("/")[1] === "packs";
  const path = learning ? LEARNING : APPOINTMENTS;
  const body = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بررسی پرداخت آزمایشی"),
    h("div", { class: "row" },
      h("a", { class: `btn ${learning ? "ghost" : "primary"} small`, href: "#payment-reviews",
        "aria-current": !learning ? "page" : undefined }, "نوبت‌ها"),
      h("a", { class: `btn ${learning ? "primary" : "ghost"} small`, href: "#payment-reviews/packs",
        "aria-current": learning ? "page" : undefined }, "بسته‌های آموزشی"))), body);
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
        !learning && h("strong", {}, `${fa(item.amount.toLocaleString("fa-IR"))} ریال`),
        h("small", {}, faDateTime(item.verified_at)),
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
