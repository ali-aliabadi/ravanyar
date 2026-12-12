import { api, busy, confirmAction, fa, faDateTime, h } from "./lib.js";
import { visibleRoute } from "./mvp.js";

const APPOINTMENTS = "/admin/payment-reviews";
const PACKS = "/admin/learning-pack-payment-reviews";
const WORKSHOPS = "/admin/workshop-payment-reviews";
const MARKETPLACE = "/admin/marketplace-payment-reviews";
const RECONCILIATION = {
  appointments: { endpoint: APPOINTMENTS, back: "#payment-reviews", title: "مطابقت پرداخت نوبت" },
  packs: { endpoint: PACKS, back: "#payment-reviews/packs", title: "مطابقت پرداخت بستهٔ آموزشی" },
  workshops: { endpoint: WORKSHOPS, back: "#payment-reviews/workshops", title: "مطابقت پرداخت کارگاه" },
  marketplace: { endpoint: MARKETPLACE, back: "#payment-reviews/marketplace", title: "مطابقت پرداخت فروشگاه" },
};
const SECTIONS = [
  ["", "نوبت‌ها", APPOINTMENTS],
  ["/packs", "بسته‌های آموزشی", PACKS],
  ["/workshops", "کارگاه‌ها", WORKSHOPS],
  ["/marketplace", "فروشگاه", MARKETPLACE],
].filter(([suffix]) => visibleRoute(`#payment-reviews${suffix}`));
const PAGE_SIZE = 20;

async function renderReviews(view) {
  const detail = /^#payment-reviews\/(appointments|packs|workshops|marketplace)\/([0-9a-f-]{36})$/i.exec(location.hash);
  if (detail && RECONCILIATION[detail[1]]) return renderReconciliation(view, detail[2], RECONCILIATION[detail[1]]);
  const section = SECTIONS.find(([suffix]) => location.hash === `#payment-reviews${suffix}`) ?? SECTIONS[0];
  const path = section[2];
  const detailPath = Object.keys(RECONCILIATION).find((key) => RECONCILIATION[key].endpoint === path);
  const body = h("section", { class: "card stack", "aria-live": "polite" });
  const title = path === APPOINTMENTS ? "بررسی پرداخت نوبت"
    : path === PACKS ? "بررسی پرداخت بسته‌های آموزشی"
      : path === WORKSHOPS ? "بررسی پرداخت کارگاه" : "بررسی پرداخت فروشگاه";
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, title),
    h("div", { class: "row" }, SECTIONS.map(([suffix, label, endpoint]) => h("a", {
      class: `btn ${path === endpoint ? "primary" : "ghost"} small`, href: `#payment-reviews${suffix}`,
      "aria-current": path === endpoint ? "page" : undefined,
    }, label)))), body);
  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (request !== latest || !body.isConnected) return;
    if (page > 1 && !items.length) return load(page - 1);
    const rows = items.map((item) => {
      const live = item.gateway_mode === "live";
      const button = h("button", { type: "button", class: "btn ghost small" }, "ثبت بررسی");
      button.addEventListener("click", () => busy(button, async () => {
        await api("POST", `${path}/${encodeURIComponent(item.id)}`);
        if (body.isConnected) await load(page);
      }));
      return h("li", {}, h("div", { class: "meta" },
        path === APPOINTMENTS && h("strong", {}, `${fa(item.amount.toLocaleString("fa-IR"))} ریال`),
        detailPath && h("small", {}, live ? "پرداخت واقعی" : "پرداخت آزمایشی"),
        item.refund_requested_at && h("small", {}, "درخواست بررسی بازپرداخت رزرو لغوشده"),
        item.verified_at && h("small", {}, faDateTime(item.verified_at)),
        h("code", { dir: "ltr" }, item.id)),
      !live ? button : item.can_reconcile
        ? h("a", { class: "btn ghost small", href: `#payment-reviews/${detailPath}/${encodeURIComponent(item.id)}` }, "شمارهٔ پیگیری")
        : h("small", { class: "muted" }, "شمارهٔ پیگیری در دسترس نیست."));
    });
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    body.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "پرداختی در انتظار بررسی نیست."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load(1);
}

async function renderReconciliation(view, identity, { endpoint, back, title }) {
  const path = `${endpoint}/${encodeURIComponent(identity)}`;
  const body = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, title),
    h("a", { class: "btn ghost small", href: back }, "بازگشت به فهرست بررسی")), body);
  const item = await api("GET", `${path}/reference`);
  if (!body.isConnected) return;
  const done = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
    if (!await confirmAction("ثبت بررسی", "پس از ثبت، شمارهٔ پیگیری از صندوق بررسی برداشته می‌شود.",
      "ثبت بررسی") || !done.isConnected) return;
    await busy(done, async () => {
      await api("POST", path);
      if (done.isConnected) location.hash = back;
    });
  } }, "ثبت بررسی");
  body.append(h("dl", { class: "rows" },
    h("div", {}, h("dt", {}, "شمارهٔ پیگیری"), h("dd", {}, h("code", { dir: "ltr" }, item.reference))),
    h("div", {}, h("dt", {}, "مبلغ پرداخت"), h("dd", {}, `${fa(item.amount.toLocaleString("fa-IR"))} ریال`)),
    h("div", {}, h("dt", {}, "زمان تأیید"), h("dd", {}, faDateTime(item.verified_at))),
    item.refund_requested_at && h("div", {}, h("dt", {}, "درخواست بررسی بازپرداخت"),
      h("dd", {}, faDateTime(item.refund_requested_at)))),
  h("div", {}, done));
}

export const paymentReviewTab = { id: "payment-reviews", label: "بررسی پرداخت", render: renderReviews };
