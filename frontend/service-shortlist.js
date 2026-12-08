import { api, busy, h } from "./lib.js";
import { product } from "./catalog-product.js";

const PATH = "/me/service-shortlist";
const itemPath = (id) => `${PATH}/${encodeURIComponent(id)}`;

export function saveService(item) {
  const status = h("small", { role: "status" });
  const save = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(save, async () => {
    await api("PUT", itemPath(item.id), { revision: item.provider_listing_revision });
    if (save.isConnected) status.textContent = "در فهرست خصوصی ذخیره شد.";
  }) }, "ذخیره در فهرست خصوصی");
  return h("div", { class: "row" }, save, status);
}

export async function renderServiceShortlist(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  let latest = 0;
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "خدمات ذخیره‌شده"),
    h("a", { class: "btn ghost small", href: "#marketplace/services" }, "بازگشت به خدمات")), list);

  function card(entry) {
    const remove = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(remove, async () => {
      await api("DELETE", itemPath(entry.id));
      if (list.isConnected) await refresh();
    }) }, "حذف از فهرست");
    return entry.listing ? product(entry.listing, remove) : h("article", { class: "card stack" },
      h("p", {}, "این معرفی تغییر کرده یا از فهرست برداشته شده است."),
      h("div", {}, remove));
  }

  async function refresh() {
    const request = ++latest;
    const entries = await api("GET", PATH);
    if (request !== latest || !list.isConnected) return;
    list.replaceChildren(...entries.map(card));
    if (!entries.length) list.append(h("p", { class: "card" }, "هنوز خدمتی ذخیره نکرده‌اید."));
  }
  await refresh();
}
