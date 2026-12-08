import { api, busy, h } from "./lib.js";

const PAGE_SIZE = 20;

export function listingPanel(list, path, render, emptyText = "هنوز محصولی در این فهرست نیست.") {
  let latest = 0;
  return async function load(page, filters = {}) {
    const request = ++latest;
    const query = new URLSearchParams({ ...filters, page: String(page) });
    const { items, count } = await api("GET", `${path}?${query}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, text) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target, filters)) }, text);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((item) => render(item, page)))
      : h("p", { class: "muted" }, emptyText),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  };
}
