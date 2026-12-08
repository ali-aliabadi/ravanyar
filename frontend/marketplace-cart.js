import { api, busy, confirmAction, fa, field, h, toast } from "./lib.js";

const CART = "/me/marketplace-cart";
const itemPath = (id) => `${CART}/${encodeURIComponent(id)}`;
export const priceLabel = (amount) => amount === 0 ? "رایگان" : `${fa(amount.toLocaleString("fa-IR"))} ریال`;

export function addToCart(id) {
  const button = h("button", { type: "button", class: "btn ghost small",
    onclick: () => busy(button, async () => {
      await api("PUT", itemPath(id), {});
      if (button.isConnected) toast("محصول در سبد خرید ذخیره شد.", true);
    }) }, "افزودن به سبد خرید");
  return button;
}

export async function renderMarketplaceCart(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  let latest = 0;

  async function load() {
    const request = ++latest;
    const { items, subtotal_rial, revision } = await api("GET", `${CART}/quote`);
    if (!list.isConnected || request !== latest) return;
    const rows = items.map((item) => {
      const qty = h("input", { type: "number", min: 1, max: 9, value: item.quantity, required: true });
      const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ تعداد");
      const remove = h("button", { type: "button", class: "btn ghost small",
        onclick: () => busy(remove, async () => {
          await api("DELETE", itemPath(item.id));
          if (list.isConnected) await load();
        }) }, "حذف از سبد");
      const quantity = h("form", { class: "row", onsubmit: (event) => {
        event.preventDefault();
        busy(save, async () => {
          await api("PUT", itemPath(item.id), { quantity: Number(qty.value) });
          if (list.isConnected) await load();
        });
      } }, field("تعداد", qty), save);
      return h("article", { class: "card stack" },
        h("h2", { dir: "auto" }, item.title ?? "محصول دیگر در دسترس نیست"),
        item.title && h("small", {}, item.price_rial === null ? "قیمت اعلام نشده"
          : `قیمت واحد ${priceLabel(item.price_rial)}`),
        item.line_total_rial !== null && h("strong", {}, `جمع محصول ${priceLabel(item.line_total_rial)}`),
        item.title && quantity, remove);
    });
    const draft = h("button", { type: "button", class: "btn primary small", onclick: async () => {
      if (!await confirmAction("ذخیرهٔ پیش‌نویس سفارش",
        "پیش‌نویس خصوصی با قیمت‌های فعلی در حساب شما ذخیره می‌شود.", "ذخیرهٔ پیش‌نویس") || !draft.isConnected) return;
      await busy(draft, async () => {
        try {
          const result = await api("POST", "/me/marketplace-orders", { revision });
          if (draft.isConnected) location.hash = `marketplace/orders/${encodeURIComponent(result.id)}`;
        } catch (error) {
          if (error.status !== 409) throw error;
          if (!draft.isConnected) return;
          await load();
          toast("قیمت یا محتویات سبد به‌روز شد. پیش‌نویس را دوباره مرور کنید.");
        }
      });
    } }, "ذخیرهٔ پیش‌نویس سفارش");
    if (rows.length) rows.push(h("div", { class: "card row" }, subtotal_rial === null
      ? h("p", {}, "برخی محصولات در دسترس نیستند یا قیمت ندارند. جمع سبد هنوز مشخص نیست.")
      : h("strong", {}, `جمع سبد خرید ${fa(subtotal_rial.toLocaleString("fa-IR"))} ریال`),
    revision && draft));
    else rows.push(h("p", { class: "muted" }, "سبد خرید خالی است."));
    list.replaceChildren(...rows);
  }

  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "سبد خرید"),
    h("a", { class: "btn ghost small", href: "#marketplace" }, "بازگشت به فروشگاه"),
    h("a", { class: "btn ghost small", href: "#marketplace/orders" }, "پیش‌نویس‌های سفارش")), list);
  await load();
}
