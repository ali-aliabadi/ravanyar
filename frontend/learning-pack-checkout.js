import { api, busy, confirmAction, fa, faDateTime, h, livePaymentDestination, sandboxPaymentDestination, toast } from "./lib.js";
import { worksheetPanel } from "./learning-pack-worksheet.js";
import { anonymousFeedback } from "./learning-pack-feedback.js";
import { packAudio, packVideo } from "./learning-pack-media.js";
import { artsTopicLink } from "./arts.js";
import { sourceCitation } from "./explore.js";

const PATH = "/me/learning-pack-purchases";
export const PACK_PURCHASES = "#marketplace/learning-packs/purchases";
const PAGE_SIZE = 20;
const STATUS = {
  pending: "در انتظار تأیید پرداخت",
  failed: "پرداخت آغاز نشد",
  granted: "پرداخت تأیید شد",
  review: "پرداخت تأیید شد و نیاز به بررسی دارد",
};
const available = (receipt) => receipt.status === "granted" && Date.parse(receipt.access_until) > Date.now();
const isLive = (receipt) => receipt.gateway_mode === "live";
const statusText = (receipt) => receipt.demo ? "دسترسی آزمایشی ثبت شد" : STATUS[receipt.status];
const destination = (live, url) => live ? livePaymentDestination(url) : sandboxPaymentDestination(url);

function completionControl(path, initial, canMark, onChange) {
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
    onChange?.(Boolean(completed));
  }));
  show();
  return panel;
}

export function packCheckout(pack, terms) {
  const live = pack.live_checkout_available;
  const demo = pack.demo_checkout_available;
  return h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
    const button = event.currentTarget;
    const title = demo ? "دسترسی آزمایشی بسته" : live ? "خرید بسته با زرین‌پال" : "پرداخت آزمایشی بسته";
    const notice = demo ? "\nهزینه‌ای دریافت نمی‌شود." : "";
    const details = `${pack.title} · نسخهٔ ${fa(pack.edition)} · ${terms}${notice}`;
    const confirmed = await confirmAction(title, details,
      demo ? "تأیید دسترسی آزمایشی" : live ? "رفتن به درگاه پرداخت" : "رفتن به درگاه آزمایشی");
    if (!confirmed || !button.isConnected) return;
    await busy(button, async () => {
      let intent;
      try {
        intent = await api("POST", demo ? `${PATH}/test-order` : PATH,
          { pack_id: pack.id, edition: pack.edition, expected_amount: pack.price_rial });
      } catch (error) {
        if (error.detail === "payment_amount_changed") return toast("قیمت بسته تغییر کرده است. فهرست بسته‌ها را دوباره باز کنید.");
        throw error;
      }
      if (!button.isConnected) return;
      if (intent.amount !== pack.price_rial) throw new Error("The quoted price changed");
      if (demo) {
        location.hash = `${PACK_PURCHASES}/${encodeURIComponent(intent.id)}`;
        return;
      }
      location.assign(destination(live, intent.payment_url));
    });
  } }, demo ? "باز کردن بسته به‌صورت آزمایشی" : live ? "خرید بسته" : "خرید آزمایشی");
}

export async function renderPackPurchases(view) {
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "خریدهای من"),
    h("a", { class: "btn ghost small", href: "#marketplace/learning-packs" }, "بازگشت به بسته‌های آموزشی")), panel);
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${PATH}?page=${page}`);
    if (!panel.isConnected || request !== latest) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    const rows = items.map((item) => h("li", {},
      h("div", { class: "meta" }, h("strong", {}, statusText(item)),
        !isLive(item) && !item.demo && h("small", {}, "پرداخت آزمایشی"),
        h("time", { datetime: item.created_at }, faDateTime(item.created_at))),
      h("a", { class: "btn ghost small", href: `${PACK_PURCHASES}/${encodeURIComponent(item.id)}` }, "جزئیات خرید")));
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز خریدی ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}

export async function renderPackPurchase(view, identity, { sandbox, liveVerification, fromGateway, cancelled, showLesson }) {
  const id = encodeURIComponent(identity);
  const receipt = `${PACK_PURCHASES}/${id}`;
  const path = `${PATH}/${id}`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, showLesson ? "درس خریداری‌شده" : "جزئیات خرید"),
    h("a", { class: "btn ghost small", href: showLesson ? receipt : PACK_PURCHASES },
      showLesson ? "بازگشت به جزئیات خرید" : "همهٔ خریدها")), panel);
  if (showLesson) {
    const lesson = await api("GET", `${path}/lesson`);
    const feedback = h("div", {});
    const updateFeedback = (completed) => {
      feedback.hidden = !completed;
      feedback.replaceChildren();
      if (completed) feedback.append(anonymousFeedback(`${path}/anonymous-feedback`, lesson.edition));
    };
    if (lesson.anonymous_feedback_available) updateFeedback(Boolean(lesson.completed_at));
    if (panel.isConnected) panel.replaceChildren(
      h("h2", { dir: "auto" }, lesson.title), h("small", {}, `نسخهٔ ${fa(lesson.edition)}`),
      h("p", { class: "learning-text", dir: "auto" }, lesson.text),
      worksheetPanel(lesson.worksheet_text,
        lesson.worksheet_download_allowed && `${path}/lesson/worksheet`),
      packAudio(lesson.audio_id, `${path}/lesson/audio`),
      packVideo(lesson.video_id, `${path}/lesson/video`),
      artsTopicLink(lesson.arts_topic),
      sourceCitation(lesson.source_resource),
      completionControl(path, lesson.completed_at, true, lesson.anonymous_feedback_available ? updateFeedback : null),
      lesson.anonymous_feedback_available && feedback);
    return;
  }
  const canVerify = (result) => result.status === "pending" && (isLive(result) ? liveVerification : sandbox);
  async function verify() {
    show(await api("POST", `${path}/verify`));
  }
  function show(result, wasCancelled = false) {
    if (!panel.isConnected) return;
    const live = isLive(result);
    const label = result.status === "review" && result.reviewed_at
      ? "بررسی پرداخت ثبت شده است" : statusText(result);
    panel.replaceChildren(
      !live && h("small", { class: "muted" }, result.demo ? "هزینه‌ای دریافت نشد" : "پرداخت آزمایشی"),
      wasCancelled && result.status === "pending" &&
        h("p", {}, "پرداخت در درگاه کامل نشد. اگر پرداخت کرده‌اید، وضعیت را بررسی کنید."),
      h("p", { role: "status" }, label),
      h("p", {}, `نسخهٔ ${fa(result.edition)} · ${result.demo ? "مبلغ نمایشی: " : ""}${fa(result.amount)} ریال`),
      result.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(result.reference))),
      result.status === "review" && h("p", {}, "شناسهٔ خرید ", h("code", { dir: "ltr" }, result.id)),
      result.access_until && h("p", {}, `مهلت دسترسی ${faDateTime(result.access_until)}`),
      result.completed_at && completionControl(path, result.completed_at, false),
      available(result) && h("a", { class: "btn primary small", href: `${receipt}/lesson` }, "باز کردن درس"),
      result.can_resume && h("button", { class: "btn primary small", type: "button",
        onclick: (event) => {
          const button = event.currentTarget;
          return busy(button, async () => {
            const intent = await api("POST", `${path}/resume`);
            if (!button.isConnected) return;
            if (intent.amount !== result.amount) throw new Error("The quoted price changed");
            location.assign(destination(live, intent.payment_url));
          });
        } }, live ? "ادامهٔ پرداخت" : "ادامهٔ پرداخت آزمایشی"),
      canVerify(result) && h("button", { class: "btn ghost small", type: "button",
        onclick: (event) => busy(event.currentTarget, verify) }, "بررسی دوبارهٔ پرداخت"));
  }
  const result = await api("GET", path);
  if (!panel.isConnected) return;
  show(result, cancelled);
  if (fromGateway && canVerify(result)) await busy(null, verify);
}
