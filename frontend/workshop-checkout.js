import { api, busy, confirmAction, fa, faDateTime, h, sandboxPaymentDestination } from "./lib.js";

const PATH = "/me/workshop-checkouts";
export const WORKSHOP_CHECKOUTS = "#workshops/payments";
const STATUS = {
  pending: "در انتظار تأیید پرداخت",
  failed: "پرداخت آزمایشی آغاز نشد",
  booked: "صندلی پس از پرداخت آزمایشی رزرو شد",
  review: "پرداخت آزمایشی تأیید شد و رزرو نیاز به بررسی دارد",
};

export function workshopCheckoutButton(item) {
  return h("button", { class: "btn ghost small", type: "button", onclick: (event) => {
    const button = event.currentTarget;
    return busy(button, async () => {
      const { version, text } = await api("GET", "/workshops/participation-rules");
      if (!button.isConnected) return;
      const terms = `${fa(item.price_rial)} ریال در درگاه آزمایشی. صندلی حداکثر ۱۰ دقیقه نگه داشته می‌شود.\n\n${text}`;
      const confirmed = await confirmAction("قواعد کارگاه و پرداخت آزمایشی", terms, "پذیرش و رفتن به درگاه آزمایشی");
      if (!confirmed || !button.isConnected) return;
      const intent = await api("POST", PATH, {
        workshop_id: item.id, publication: item.published_at, amount: item.price_rial, version,
      });
      if (!button.isConnected) return;
      if (intent.amount !== item.price_rial) throw new Error("The quoted price changed");
      location.assign(sandboxPaymentDestination(intent.payment_url));
    });
  } }, item.checkout_on_hold ? "ادامهٔ پرداخت آزمایشی" : "ثبت‌نام با پرداخت آزمایشی");
}

export async function renderWorkshopCheckouts(view, sandbox, identity, fromGateway) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, identity ? "رسید آزمایشی کارگاه" : "پرداخت‌های آزمایشی کارگاه"),
    h("a", { class: "btn ghost small", href: identity ? WORKSHOP_CHECKOUTS : "#workshops/registrations" },
      identity ? "همهٔ پرداخت‌های آزمایشی" : "رزروهای کارگاه")), panel);

  if (identity) {
    const path = `${PATH}/${encodeURIComponent(identity)}`;
    async function show(verify) {
      const receipt = verify ? await api("POST", `${path}/verify`) : await api("GET", path);
      if (!panel.isConnected) return;
      panel.replaceChildren(
        h("p", { role: "status" }, receipt.reviewed_at ? "بررسی پرداخت آزمایشی ثبت شد" : STATUS[receipt.status]),
        h("p", {}, `${fa(receipt.amount)} ریال`),
        receipt.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(receipt.reference))),
        receipt.status === "pending" && h("p", {}, `مهلت نگهداری صندلی ${faDateTime(receipt.expires_at)}`),
        receipt.status === "pending" && sandbox && h("button", { class: "btn ghost small", type: "button",
          onclick: (event) => busy(event.currentTarget, () => show(true)) }, "بررسی دوبارهٔ پرداخت"),
        receipt.status === "booked" && h("a", { class: "btn primary small", href: "#workshops/registrations" }, "دیدن رزرو کارگاه"));
    }
    await show(sandbox && fromGateway);
    return;
  }

  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, STATUS[item.status]),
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
