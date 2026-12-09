import { api, busy, confirmAction, fa, faDateTime, h, sandboxPaymentDestination } from "./lib.js";

const PATH = "/me/learning-pack-purchases";
export const PACK_PURCHASES = "#marketplace/learning-packs/purchases";
const PAGE_SIZE = 20;
const STATUS = {
  pending: "در انتظار تأیید پرداخت",
  failed: "پرداخت آزمایشی آغاز نشد",
  granted: "پرداخت آزمایشی تأیید شد",
  review: "پرداخت تأیید شد و نیاز به بررسی دارد",
};
const available = (receipt) => receipt.status === "granted" && Date.parse(receipt.access_until) > Date.now();

function completionControl(path, initial, canMark) {
  let completed = initial;
  const status = h("p", { class: "muted", role: "status" });
  const action = h("button", { class: "btn ghost small", type: "button" });
  const panel = h("div", { class: "stack" }, status, h("div", {}, action));
  function show() {
    panel.hidden = !completed && !canMark;
    status.hidden = !completed;
    status.textContent = completed ? `درس کامل شد · ${faDateTime(completed)}` : "";
    action.textContent = completed ? "لغو ثبت تکمیل درس" : "درس را کامل کردم";
    action.setAttribute("aria-pressed", String(Boolean(completed)));
  }
  action.addEventListener("click", () => busy(action, async () => {
    const result = await api("PUT", `${path}/completion`, { complete: !completed });
    if (!panel.isConnected) return;
    completed = result.completed_at;
    show();
  }));
  show();
  return panel;
}

export function packCheckout(pack, terms) {
  return h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
    const button = event.currentTarget;
    const confirmed = await confirmAction("پرداخت آزمایشی بسته", terms, "رفتن به درگاه آزمایشی");
    if (!confirmed || !button.isConnected) return;
    await busy(button, async () => {
      const intent = await api("POST", PATH, { pack_id: pack.id, edition: pack.edition, expected_amount: pack.price_rial });
      if (!button.isConnected) return;
      if (intent.amount !== pack.price_rial) throw new Error("The quoted price changed");
      location.assign(sandboxPaymentDestination(intent.payment_url));
    });
  } }, "خرید آزمایشی");
}

export async function renderPackPurchases(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "خریدهای آزمایشی من"),
    h("a", { class: "btn ghost small", href: "#marketplace/learning-packs" }, "بازگشت به بسته‌های آموزشی")), panel);
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, STATUS[item.status]),
        h("time", { datetime: item.created_at }, faDateTime(item.created_at))),
      h("a", { class: "btn ghost small", href: `${PACK_PURCHASES}/${encodeURIComponent(item.id)}` }, "جزئیات خرید")));
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز خریدی ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}

export async function renderPackPurchase(view, identity, { sandbox, fromGateway, showLesson }) {
  const id = encodeURIComponent(identity);
  const receipt = `${PACK_PURCHASES}/${id}`;
  const path = `${PATH}/${id}`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, showLesson ? "درس خریداری‌شده" : "جزئیات خرید آزمایشی"),
    h("a", { class: "btn ghost small", href: showLesson ? receipt : PACK_PURCHASES },
      showLesson ? "بازگشت به جزئیات خرید" : "همهٔ خریدهای آزمایشی")), panel);
  if (showLesson) {
    const lesson = await api("GET", `${path}/lesson`);
    if (panel.isConnected) panel.replaceChildren(
      h("h2", { dir: "auto" }, lesson.title), h("small", {}, `نسخهٔ ${fa(lesson.edition)}`),
      h("p", { class: "learning-text", dir: "auto" }, lesson.text),
      completionControl(path, lesson.completed_at, true));
    return;
  }
  async function load(verify = false) {
    const result = await (verify ? api("POST", `${path}/verify`) : api("GET", path));
    if (!panel.isConnected) return;
    const label = result.status === "review" && result.reviewed_at
      ? "بررسی پرداخت ثبت شده است" : STATUS[result.status];
    panel.replaceChildren(h("p", { role: "status" }, label),
      h("p", {}, `نسخهٔ ${fa(result.edition)} · ${result.amount.toLocaleString("fa-IR")} ریال`),
      result.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(result.reference))),
      result.status === "review" && h("p", {}, "شناسهٔ خرید ", h("code", { dir: "ltr" }, result.id)),
      result.access_until && h("p", {}, `مهلت دسترسی ${faDateTime(result.access_until)}`),
      result.completed_at && completionControl(path, result.completed_at, false),
      available(result) && h("a", { class: "btn primary small", href: `${receipt}/lesson` }, "باز کردن درس"),
      result.can_resume && sandbox && h("button", { class: "btn primary small", type: "button",
        onclick: (event) => {
          const button = event.currentTarget;
          return busy(button, async () => {
            const intent = await api("POST", `${path}/resume`);
            if (!button.isConnected) return;
            if (intent.amount !== result.amount) throw new Error("The quoted price changed");
            location.assign(sandboxPaymentDestination(intent.payment_url));
          });
        } }, "ادامهٔ پرداخت آزمایشی"),
      result.status === "pending" && sandbox && h("button", { class: "btn ghost small", type: "button",
        onclick: (event) => busy(event.currentTarget, () => load(true)) }, "بررسی دوبارهٔ پرداخت"));
  }
  await load(sandbox && fromGateway);
}
