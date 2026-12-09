import { api, busy, confirmAction, fa, faDateTime, h, livePaymentDestination, sandboxPaymentDestination } from "./lib.js";
import { refundReview } from "./payment-receipts.js";

const PATH = "/me/workshop-checkouts";
export const WORKSHOP_CHECKOUTS = "#workshops/payments";
const STATUS = {
  pending: "در انتظار تأیید پرداخت",
  failed: "پرداخت آغاز نشد",
  booked: "صندلی پس از پرداخت رزرو شد",
  review: "پرداخت تأیید شد و رزرو نیاز به بررسی دارد",
};
const isLive = (receipt) => receipt.gateway_mode === "live";
const statusText = (receipt) => receipt.demo ? "صندلی آزمایشی رزرو شد" : STATUS[receipt.status];

export function workshopCheckoutButton(item) {
  const live = item.live_checkout_available;
  const demo = item.demo_checkout_available;
  const label = demo ? "رزرو آزمایشی" : live ? "پرداخت" : "پرداخت آزمایشی";
  return h("button", { class: "btn ghost small", type: "button", onclick: (event) => {
    const button = event.currentTarget;
    return busy(button, async () => {
      const { version, text } = await api("GET", "/workshops/participation-rules");
      if (!button.isConnected) return;
      const notice = demo ? "هزینه‌ای دریافت نمی‌شود." : "صندلی حداکثر ۱۰ دقیقه نگه داشته می‌شود.";
      const terms = `${item.title} · ${item.price_rial.toLocaleString("fa-IR")} ریال. ${notice}\n\n${text}`;
      const confirmed = await confirmAction(`قواعد کارگاه و ${label}`, terms,
        demo ? "پذیرش و رزرو آزمایشی" : live ? "پذیرش و رفتن به درگاه پرداخت" : "پذیرش و رفتن به درگاه آزمایشی");
      if (!confirmed || !button.isConnected) return;
      const intent = await api("POST", demo ? `${PATH}/test-order` : PATH, {
        workshop_id: item.id, publication: item.published_at, amount: item.price_rial, version,
      });
      if (!button.isConnected) return;
      if (intent.amount !== item.price_rial) throw new Error("The quoted price changed");
      if (demo) {
        location.hash = `${WORKSHOP_CHECKOUTS}/${encodeURIComponent(intent.id)}`;
        return;
      }
      location.assign(live ? livePaymentDestination(intent.payment_url) : sandboxPaymentDestination(intent.payment_url));
    });
  } }, demo ? label : item.checkout_on_hold ? `ادامهٔ ${label}` : `ثبت‌نام با ${label}`);
}

export async function renderWorkshopCheckouts(view, identity, { sandbox, liveVerification, source }) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, identity ? "رسید کارگاه" : "پرداخت‌های کارگاه"),
    h("a", { class: "btn ghost small", href: identity ? WORKSHOP_CHECKOUTS : "#workshops/registrations" },
      identity ? "همهٔ پرداخت‌های کارگاه" : "رزروهای کارگاه")), panel);

  if (identity) {
    const path = `${PATH}/${encodeURIComponent(identity)}`;
    const canVerify = (receipt) => receipt.status === "pending" && (isLive(receipt) ? liveVerification : sandbox);
    async function verify() {
      show(await api("POST", `${path}/verify`));
    }
    async function reload() {
      show(await api("GET", path));
    }
    function show(receipt, cancelled = false) {
      if (!panel.isConnected) return;
      panel.replaceChildren(
        !isLive(receipt) && h("small", { class: "muted" },
          receipt.demo ? "رزرو آزمایشی · هزینه‌ای دریافت نشد" : "پرداخت آزمایشی"),
        cancelled && receipt.status === "pending" && h("p", {}, "پرداخت در درگاه کامل نشد. اگر پرداخت کرده‌اید، وضعیت را بررسی کنید."),
        h("p", { role: "status" }, receipt.status === "review" && receipt.reviewed_at
          ? "بررسی پرداخت ثبت شد" : statusText(receipt)),
        h("p", {}, `${receipt.demo ? "مبلغ نمایشی: " : ""}${fa(receipt.amount)} ریال`),
        receipt.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(receipt.reference))),
        receipt.seat_cancelled_at && h("p", {}, `رزرو صندلی در ${faDateTime(receipt.seat_cancelled_at)} لغو شد.`),
        receipt.refund_review && refundReview(path, receipt.refund_review, reload),
        receipt.status === "pending" && h("p", {}, `مهلت نگهداری صندلی ${faDateTime(receipt.expires_at)}`),
        canVerify(receipt) && h("button", { class: "btn ghost small", type: "button",
          onclick: (event) => busy(event.currentTarget, verify) }, "بررسی دوبارهٔ پرداخت"),
        receipt.status === "pending" && h("a", { class: "btn ghost small", href: "#workshops" }, "بازگشت به فهرست کارگاه‌ها"),
        receipt.status === "booked" && h("a", { class: "btn primary small", href: "#workshops/registrations" }, "دیدن رزرو کارگاه"));
    }
    const receipt = await api("GET", path);
    if (!panel.isConnected) return;
    show(receipt, source === "cancelled");
    if (source === "return" && canVerify(receipt)) await busy(null, verify);
    return;
  }

  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, statusText(item)),
        !isLive(item) && !item.demo && h("small", {}, "پرداخت آزمایشی"),
        h("time", { datetime: item.created_at }, faDateTime(item.created_at))),
      h("a", { class: "btn ghost small", href: `${WORKSHOP_CHECKOUTS}/${encodeURIComponent(item.id)}` }, "دیدن رسید")));
    const go = (page, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(page)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز پرداختی ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * 20 < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load(1);
}
