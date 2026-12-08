import { api, busy, fa, faDateTime, h } from "./lib.js";

const PATH = "/admin/payment-reviews";
const PAGE_SIZE = 20;

async function renderReviews(view) {
  const body = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بررسی پرداخت آزمایشی"),
    h("p", { class: "muted" }, "پرداخت‌های تأییدشده‌ای که برایشان نوبتی ثبت نشده است.")), body);
  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (request !== latest || !body.isConnected) return;
    if (page > 1 && !items.length) return load(page - 1);
    const rows = items.map((item) => {
      const button = h("button", { type: "button", class: "btn ghost small" }, "ثبت بررسی");
      button.addEventListener("click", () => busy(button, async () => {
        await api("POST", `${PATH}/${encodeURIComponent(item.id)}`);
        if (body.isConnected) await load(page);
      }));
      return h("li", {}, h("div", { class: "meta" },
        h("strong", {}, `${fa(item.amount.toLocaleString("fa-IR"))} ریال`),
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
