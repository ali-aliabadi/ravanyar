import { api, busy, confirmAction, fa, faDateTime, h } from "./lib.js";
import { listingPanel } from "./catalog-listing.js";
import { priceLabel } from "./marketplace-cart.js";

const PATH = "/me/marketplace-orders";
const BASE = "#marketplace/orders";
const link = (href, label) => h("a", { class: "btn ghost small", href }, label);

async function openDraft(view, identity) {
  const path = `${PATH}/${encodeURIComponent(identity)}`;
  const panel = h("article", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پیش‌نویس سفارش"),
    link(BASE, "بازگشت به پیش‌نویس‌ها")), panel);
  const draft = await api("GET", path);
  if (!panel.isConnected) return;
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
    h("div", {}, remove));
}

export async function renderOrderDrafts(view, identity) {
  if (identity) return openDraft(view, identity);
  const list = h("section", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پیش‌نویس‌های سفارش"),
    link("#marketplace/cart", "بازگشت به سبد خرید")), list);
  const load = listingPanel(list, PATH, (item) => h("article", { class: "card row" },
    h("time", { datetime: item.created_at }, faDateTime(item.created_at)),
    link(`${BASE}/${encodeURIComponent(item.id)}`, "دیدن پیش‌نویس")), "هنوز پیش‌نویسی ذخیره نکرده‌اید.");
  await load(1);
}
