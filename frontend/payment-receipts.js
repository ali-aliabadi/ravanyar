import { api, busy, chip, confirmAction, fa, faDateTime, h } from "./lib.js";

const PATH = "/me/payment-receipts";
const PENDING = "/me/pending-payment-checkouts";
const PAGE_SIZE = 20;
const paymentMode = (item) => chip(item.gateway_mode === "live" ? "پرداخت واقعی" : "پرداخت آزمایشی");
const amountLabel = (amount) => `${fa(amount.toLocaleString("fa-IR"))} ریال`;
const dateLabel = (receipt) => receipt.verified_at
  ? `زمان تأیید: ${faDateTime(receipt.verified_at)}`
  : `زمان شروع پرداخت: ${faDateTime(receipt.created_at)}`;
const outcome = (receipt) => receipt.refund_review
  ? chip("پرداخت تأیید شده، نوبت لغو شده", "off") : receipt.status === "booked"
  ? chip("پرداخت تأیید شد و نوبت ثبت شد", "ok")
  : receipt.reviewed_at ? chip("بررسی شد، نوبتی ثبت نشده است", "off")
    : chip("پرداخت تأیید شد؛ نوبت نیاز به بررسی دارد", "warn");

export function refundReceiptLink(id) {
  return id && h("a", { class: "btn ghost small", href: `#bookings/receipts/${encodeURIComponent(id)}` },
    "رسید و بررسی بازپرداخت");
}

export async function renderPaymentReceipts(view, id) {
  const body = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "رسیدهای پرداخت")), body);
  if (id) {
    const path = `${PATH}/${encodeURIComponent(id)}`;
    async function load() {
      const receipt = await api("GET", path);
      if (!body.isConnected) return;
      body.replaceChildren(h("h2", {}, amountLabel(receipt.amount)),
        h("p", {}, dateLabel(receipt)), h("div", { class: "row" }, paymentMode(receipt), outcome(receipt)),
        receipt.booking_start_at && h("p", {}, `زمان فعلی نوبت: ${faDateTime(receipt.booking_start_at)}`),
        h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(receipt.reference))),
        receipt.refund_review && refundReview(path, receipt.refund_review, load),
        h("div", {}, h("a", { class: "btn ghost", href: "#bookings/receipts" }, "همهٔ رسیدها")));
    }
    await load();
    return;
  }
  await renderHistory(body, PATH, "هنوز رسید پرداخت تأییدشده‌ای ندارید.", (receipt) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, amountLabel(receipt.amount)),
        h("small", {}, dateLabel(receipt)), h("div", { class: "row" }, paymentMode(receipt), outcome(receipt))),
      h("a", { class: "btn ghost small", href: `#bookings/receipts/${encodeURIComponent(receipt.id)}` },
        "باز کردن رسید")));
}

export function refundReview(path, state, reload) {
  if (state.reviewed_at) return h("p", { role: "status" },
    `بررسی درخواست بازپرداخت ثبت شد. ${faDateTime(state.reviewed_at)}`);
  const pending = Boolean(state.requested_at);
  const label = pending ? "پس گرفتن درخواست" : "درخواست بررسی بازپرداخت";
  const action = h("button", { class: "btn ghost small", type: "button" }, label);
  action.addEventListener("click", () => busy(action, async () => {
    if (!pending && !await confirmAction(label, state.notice, "پذیرش و ثبت درخواست")) return;
    if (!action.isConnected) return;
    await api(pending ? "DELETE" : "POST", `${path}/refund-review`, pending ? null : { version: state.version });
    if (action.isConnected) await reload();
  }));
  return h("div", { class: "row" }, pending && chip("در انتظار بررسی بازپرداخت", "warn"), action);
}

export async function renderPendingPayments(view, ctx) {
  const body = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پرداخت‌های در انتظار تأیید"),
    h("a", { class: "btn ghost small", href: "#bookings/receipts" }, "رسیدهای پرداخت")), body);
  await renderHistory(body, PENDING, "پرداختی در انتظار تأیید ندارید.", (item) => h("li", {},
    h("div", { class: "meta" }, h("strong", {}, amountLabel(item.amount)),
      h("small", {}, dateLabel(item)), paymentMode(item), Date.parse(item.expires_at) <= Date.now()
        ? chip("مهلت نگهداری نوبت گذشته", "off") : chip("در انتظار بررسی", "warn")),
    (item.gateway_mode === "live" ? ctx.paymentLiveVerification : ctx.paymentSandbox)
      ? h("a", { class: "btn ghost small", href: `#bookings/checkout/${encodeURIComponent(item.id)}` },
        "بررسی وضعیت پرداخت") : h("small", { class: "muted" }, "درگاه در دسترس نیست.")));
}

async function renderHistory(body, path, empty, row) {
  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (!body.isConnected || request !== latest) return;
    if (page > 1 && !items.length) return load(page - 1);
    const rows = items.map(row);
    const nav = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    body.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, empty),
    h("div", { class: "row" }, page > 1 && nav(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && nav(page + 1, "صفحهٔ بعد"),
      h("a", { class: "btn ghost small", href: "#bookings" }, "نوبت‌های من")));
  }
  await load(1);
}
