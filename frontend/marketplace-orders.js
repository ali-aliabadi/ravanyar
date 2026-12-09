import { api, busy, confirmAction, fa, faDateTime, h, sandboxPaymentDestination } from "./lib.js";
import { deliveryStatus } from "./marketplace-delivery.js";
import { listingPanel } from "./catalog-listing.js";
import { priceLabel } from "./marketplace-cart.js";

const PATH = "/me/marketplace-orders";
const BASE = "#marketplace/orders";
const PAYMENTS = "/me/marketplace-sandbox-payments";
const STATUS = {
  pending: "در انتظار تأیید پرداخت آزمایشی",
  failed: "پرداخت آزمایشی آغاز نشد",
  verified: "پرداخت آزمایشی تأیید شد",
  review: "پرداخت آزمایشی نیاز به بررسی دارد",
};
const link = (href, label) => h("a", { class: "btn ghost small", href }, label);

async function openDraft(view, identity, sandbox) {
  const path = `${PATH}/${encodeURIComponent(identity)}`;
  const panel = h("article", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پیش‌نویس سفارش"),
    link(BASE, "بازگشت به پیش‌نویس‌ها")), panel);
  const draft = await api("GET", path);
  if (!panel.isConnected) return;
  const checkout = h("button", { class: "btn primary small", type: "button", onclick: async () => {
    if (!await confirmAction("پرداخت آزمایشی سفارش",
      `مبلغ آزمایشی ${priceLabel(draft.subtotal_rial)} است.`, "رفتن به درگاه آزمایشی")
      || !checkout.isConnected) return;
    await busy(checkout, async () => {
      const intent = await api("POST", `${path}/sandbox`);
      if (!checkout.isConnected) return;
      if (intent.amount !== draft.subtotal_rial) throw new Error("The quoted price changed");
      location.assign(sandboxPaymentDestination(intent.payment_url));
    });
  } }, "پرداخت آزمایشی");
  const remove = h("button", { class: "btn danger small", type: "button", onclick: async () => {
    if (!await confirmAction("حذف پیش‌نویس", "این پیش‌نویس از حساب شما حذف می‌شود.", "حذف")
        || !remove.isConnected) return;
    await busy(remove, async () => {
      await api("DELETE", path);
      if (panel.isConnected) location.hash = BASE;
    });
  } }, "حذف پیش‌نویس");
  panel.replaceChildren(h("time", { datetime: draft.created_at }, faDateTime(draft.created_at)),
    h("ul", { class: "docs" }, draft.items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", { dir: "auto" }, item.title),
        h("small", {}, `${fa(item.quantity)} عدد · قیمت واحد ${priceLabel(item.price_rial)}`)),
      h("span", {}, priceLabel(item.line_total_rial))))),
    h("strong", {}, `جمع پیش‌نویس ${fa(draft.subtotal_rial.toLocaleString("fa-IR"))} ریال`),
    h("div", { class: "row" },
      sandbox && draft.sandbox_can_start && draft.subtotal_rial >= 1000 && checkout,
      draft.sandbox_payment_id && link(`${BASE}/payment/${encodeURIComponent(draft.sandbox_payment_id)}`,
        "وضعیت پرداخت آزمایشی"),
      draft.can_delete && remove));
}

export async function renderOrderDrafts(view, identity, sandbox) {
  if (identity) return openDraft(view, identity, sandbox);
  const list = h("section", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پیش‌نویس‌های سفارش"),
    link("#marketplace/cart", "بازگشت به سبد خرید")), list);
  const load = listingPanel(list, PATH, (item) => h("article", { class: "card row" },
    h("time", { datetime: item.created_at }, faDateTime(item.created_at)),
    link(`${BASE}/${encodeURIComponent(item.id)}`, "دیدن پیش‌نویس")), "هنوز پیش‌نویسی ذخیره نکرده‌اید.");
  await load(1);
}

export async function renderOrderReceipt(view, identity, sandbox, fromGateway) {
  const path = `${PAYMENTS}/${encodeURIComponent(identity)}`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پرداخت آزمایشی سفارش"),
    link(BASE, "بازگشت به پیش‌نویس‌ها")), panel);
  async function load(verify = false) {
    const result = await api(verify ? "POST" : "GET", verify ? `${path}/verify` : path);
    if (!panel.isConnected) return;
    const check = h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(true)) }, "بررسی دوبارهٔ پرداخت");
    const label = result.status === "review" && result.reviewed_at
      ? "بررسی پرداخت آزمایشی ثبت شد" : STATUS[result.status];
    panel.replaceChildren(h("p", { role: "status" }, label),
      h("p", {}, `مبلغ آزمایشی ${priceLabel(result.amount)}`),
      result.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(result.reference))),
      result.status === "verified" && deliveryStatus(result),
      h("div", { class: "row" }, sandbox && result.status === "pending" && check,
        link(`${BASE}/${encodeURIComponent(result.draft_id)}`, "دیدن پیش‌نویس")));
  }
  await load(sandbox && fromGateway);
}
