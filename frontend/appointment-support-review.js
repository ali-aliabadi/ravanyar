import { api, busy, faDateTime, h } from "./lib.js";
import { TECHNICAL_CATEGORIES } from "./appointment-support.js";

const PATH = "/admin/appointment-support-reviews";
const PAGE_SIZE = 20;

async function renderTechnicalReviews(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بررسی گزارش‌های فنی")), panel);
  let latest = 0;

  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    if (page > 1 && count <= (page - 1) * PAGE_SIZE) return load(page - 1);
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" },
        h("strong", {}, TECHNICAL_CATEGORIES[item.category]),
        h("time", { datetime: item.shared_at }, faDateTime(item.shared_at))),
      h("button", { type: "button", class: "btn ghost small",
        onclick: (event) => busy(event.currentTarget, async () => {
          await api("POST", `${PATH}/${encodeURIComponent(item.id)}`);
          if (panel.isConnected) await load(page);
        }),
      }, "ثبت بررسی")));
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "گزارشی در انتظار بررسی نیست."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  await load(1);
}

export const technicalReviewsTab = { id: "technical-reviews", label: "گزارش‌های فنی", render: renderTechnicalReviews };
