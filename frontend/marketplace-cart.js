import { api, busy, fa, field, h, toast } from "./lib.js";

const CART = "/me/marketplace-cart";
const itemPath = (id) => `${CART}/${encodeURIComponent(id)}`;
const priceLabel = (amount) => amount === 0 ? "رایگان" : `${fa(amount.toLocaleString("fa-IR"))} ریال`;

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
    const items = await api("GET", CART);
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
        item.title && h("small", {}, item.price_rial === null ? "قیمت اعلام نشده" : priceLabel(item.price_rial)),
        item.title && quantity, remove);
    });
    if (!rows.length) rows.push(h("p", { class: "muted" }, "سبد خرید خالی است."));
    list.replaceChildren(...rows);
  }

  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "سبد خرید"),
    h("a", { class: "btn ghost small", href: "#marketplace" }, "بازگشت به فروشگاه"),
    h("p", {}, "این سبد برای ذخیره و بررسی محصولات است. خرید و پرداخت هنوز در دسترس نیست.")), list);
  await load();
}
