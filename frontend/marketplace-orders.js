import { ApiError, api, busy, confirmAction, fa, faDateTime, h, livePaymentDestination, sandboxPaymentDestination } from "./lib.js";
import { deliveryStatus } from "./marketplace-delivery.js";
import { listingPanel } from "./catalog-listing.js";
import { priceLabel } from "./marketplace-cart.js";

const PATH = "/me/marketplace-orders";
const BASE = "#marketplace/orders";
const SANDBOX_STATUS = {
  pending: "در انتظار تأیید پرداخت آزمایشی",
  failed: "پرداخت آزمایشی آغاز نشد",
  verified: "پرداخت آزمایشی تأیید شد",
  review: "پرداخت آزمایشی نیاز به بررسی دارد",
  reviewed: "بررسی پرداخت آزمایشی ثبت شد",
};
const LIVE_STATUS = {
  pending: "در انتظار تأیید پرداخت",
  failed: "پرداخت آغاز نشد",
  verified: "پرداخت تأیید شد",
  review: "پرداخت نیاز به بررسی دارد",
  reviewed: "بررسی پرداخت ثبت شد",
};
const link = (href, label) => h("a", { class: "btn ghost small", href }, label);

async function openDraft(view, identity, sandbox) {
  const path = `${PATH}/${encodeURIComponent(identity)}`;
  const panel = h("article", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پیش‌نویس سفارش"),
    link(BASE, "بازگشت به پیش‌نویس‌ها")), panel);
  const draft = await api("GET", path);
  if (!panel.isConnected) return;
  const live = draft.live_can_start === true;
  const title = live ? "پرداخت سفارش" : "پرداخت آزمایشی سفارش";
  const checkout = h("button", { class: "btn primary small", type: "button", onclick: async () => {
    const amount = priceLabel(draft.subtotal_rial);
    const message = live ? `برای پرداخت ${amount} به درگاه زرین‌پال می‌روید.` : `مبلغ آزمایشی ${amount} است.`;
    const action = live ? "رفتن به درگاه پرداخت" : "رفتن به درگاه آزمایشی";
    if (!await confirmAction(title, message, action) || !checkout.isConnected) return;
    await busy(checkout, async () => {
      const intent = live ? await api("POST", `${path}/checkout`, { expected_amount: draft.subtotal_rial })
        : await api("POST", `${path}/sandbox`);
      if (!checkout.isConnected) return;
      if (intent.amount !== draft.subtotal_rial) throw new Error("The quoted price changed");
      const destination = live ? livePaymentDestination : sandboxPaymentDestination;
      location.assign(destination(intent.payment_url));
    });
  } }, live ? "پرداخت سفارش" : "پرداخت آزمایشی");
  const demo = draft.demo_can_create && h("button", { class: "btn ghost small", type: "button", onclick: async () => {
    const message = `یک سفارش نمایشی به مبلغ ${priceLabel(draft.subtotal_rial)} برای تمرین پیگیری تحویل ثبت می‌شود.`;
    if (!await confirmAction("سفارش آزمایشی", message, "ثبت سفارش آزمایشی") || !demo.isConnected) return;
    await busy(demo, async () => {
      const receipt = await api("POST", `${path}/test-order`, { expected_amount: draft.subtotal_rial });
      if (panel.isConnected) location.hash = `${BASE}/payment/${encodeURIComponent(receipt.id)}`;
    });
  } }, "ساخت سفارش آزمایشی");
  const repeatStatus = h("div", { class: "row", role: "status" });
  const repeat = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
    if (!await confirmAction("خرید دوباره",
      "از همین اقلام یک پیش‌نویس جداگانه می‌سازید. مبلغ را پیش از پرداخت دوباره بررسی می‌کنید.",
      "ساخت پیش‌نویس") || !repeat.isConnected) return;
    await busy(repeat, async () => {
      repeatStatus.replaceChildren();
      try {
        const next = await api("POST", `${path}/repeat`);
        if (panel.isConnected) location.hash = `${BASE}/${encodeURIComponent(next.id)}`;
      } catch (error) {
        if (!(error instanceof ApiError) || error.status !== 409) throw error;
        repeatStatus.append("قیمت و وضعیت عرضه را در سبد خرید بررسی کنید.", link("#marketplace/cart", "رفتن به سبد خرید"));
      }
    });
  } }, "خرید دوباره");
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
      (live || (sandbox && draft.sandbox_can_start)) && draft.subtotal_rial >= 1000 && checkout,
      draft.subtotal_rial >= 1000 && demo,
      draft.live_payment_id && link(`${BASE}/live-payment/${encodeURIComponent(draft.live_payment_id)}`,
        "وضعیت پرداخت"),
      draft.sandbox_payment_id && link(`${BASE}/payment/${encodeURIComponent(draft.sandbox_payment_id)}`,
        "وضعیت پرداخت آزمایشی"),
      draft.can_repeat && repeat, draft.can_delete && remove), draft.can_repeat && repeatStatus);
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

export async function renderOrderReceipt(view, identity, { live, enabled, fromGateway }) {
  const payments = live ? "/me/marketplace-payments" : "/me/marketplace-sandbox-payments";
  const path = `${payments}/${encodeURIComponent(identity)}`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, live ? "پرداخت سفارش" : "پرداخت آزمایشی سفارش"),
    link(BASE, "بازگشت به پیش‌نویس‌ها")), panel);
  async function load(verify = false) {
    const result = await api(verify ? "POST" : "GET", verify ? `${path}/verify` : path);
    if (!panel.isConnected) return;
    const check = h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(true)) }, "بررسی دوبارهٔ پرداخت");
    const cancel = !live && result.demo_can_cancel && h("button", {
      class: "btn danger small", type: "button", onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction("لغو سفارش آزمایشی", "این سفارش از صف ارسال آزمایشی خارج می‌شود.",
          "لغو سفارش") || !button.isConnected) return;
        await busy(button, async () => {
          await api("POST", `${path}/cancel-test-order`);
          if (panel.isConnected) await load();
        });
      },
    }, "لغو سفارش آزمایشی");
    const status = live ? LIVE_STATUS : SANDBOX_STATUS;
    const label = result.cancelled_at ? "سفارش آزمایشی لغو شد"
      : result.demo ? "سفارش شبیه‌سازی‌شده ثبت شد"
      : result.status === "review" && result.reviewed_at ? status.reviewed : status[result.status];
    panel.replaceChildren(h("p", { role: "status" }, label),
      h("p", {}, `${live ? "مبلغ پرداخت" : "مبلغ آزمایشی"} ${priceLabel(result.amount)}`),
      result.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(result.reference))),
      !live && result.status === "verified" && deliveryStatus(result),
      h("div", { class: "row" }, enabled && result.status === "pending" && check, cancel,
        link(`${BASE}/${encodeURIComponent(result.draft_id)}`, "دیدن پیش‌نویس")));
  }
  await load(enabled && fromGateway);
}
