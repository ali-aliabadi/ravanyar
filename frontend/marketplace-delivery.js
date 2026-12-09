import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";
import { listingPanel } from "./catalog-listing.js";

const PATH = "/admin/marketplace-delivery";
export const DELIVERY = "#marketplace/delivery";

export function deliveryStatus(order) {
  if (order.cancelled_at) return h("small", {}, `لغو سفارش: ${faDateTime(order.cancelled_at)}`);
  return h("div", { class: "stack" },
    order.dispatched_at
      ? h("small", {}, `ارسال آزمایشی: ${faDateTime(order.dispatched_at)}`)
      : h("small", {}, "در انتظار ارسال آزمایشی"),
    order.delivered_at && h("small", {}, `تحویل آزمایشی: ${faDateTime(order.delivered_at)}`));
}

export async function renderMarketplaceDelivery(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const status = h("select", {}, h("option", { value: "" }, "همهٔ مراحل تحویل"),
    h("option", { value: "awaiting" }, "در انتظار ارسال"),
    h("option", { value: "dispatched" }, "ارسال‌شده"),
    h("option", { value: "delivered" }, "تحویل‌شده"),
    h("option", { value: "cancelled" }, "لغوشده"));
  const query = () => status.value ? { status: status.value } : {};
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پیگیری تحویل آزمایشی"),
    h("a", { class: "btn ghost small", href: "#marketplace" }, "بازگشت به مدیریت فروشگاه")),
    h("div", { class: "card" }, field("وضعیت تحویل آزمایشی", status)), list);
  const load = listingPanel(list, PATH, (item, page) => {
    const stage = item.dispatched_at ? "delivered" : "dispatched";
    const label = stage === "delivered" ? "ثبت تحویل آزمایشی" : "ثبت ارسال آزمایشی";
    const action = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
      if (!await confirmAction(label, "وضعیت این سفارش آزمایشی به‌روز می‌شود.", label)
          || !action.isConnected) return;
      await busy(action, async () => {
        await api("PUT", `${PATH}/${encodeURIComponent(item.id)}`, { stage });
        if (action.isConnected) await load(page, query());
      });
    } }, label);
    const recorded = item.demo ? "ثبت سفارش شبیه‌سازی‌شده" : "تأیید پرداخت آزمایشی";
    return h("article", { class: "card stack" }, h("code", { dir: "ltr" }, item.id),
      h("small", {}, `${recorded}: ${faDateTime(item.verified_at)}`),
      deliveryStatus(item), !item.delivered_at && !item.cancelled_at && h("div", {}, action));
  }, "سفارشی با این وضعیت پیدا نشد.");
  status.addEventListener("change", () => busy(status, () => load(1, query())));
  await load(1);
}
