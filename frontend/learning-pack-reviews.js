import { api, busy, chip, confirmAction, field, h } from "./lib.js";
import { listingPanel } from "./catalog-listing.js";
import { worksheetPanel } from "./learning-pack-worksheet.js";
import { artsTopicLink } from "./arts.js";
import { sourceCitation } from "./explore.js";
import { leaveLearningPackMedia, packAudio, packVideo } from "./learning-pack-media.js";

export const REVIEW_HASH = "#marketplace/learning-packs/reviews";
const INBOX = "/me/learning-pack-reviews";
const LABELS = {
  "": "بدون درخواست بازبینی", pending: "در انتظار بازبین", approved: "بازبینی تأیید شد",
  changes: "در انتظار اصلاح", stale: "نیازمند بازبینی دوباره",
};
const ISSUES = {
  sources: "منابع و ارجاع‌ها", objectives: "هدف‌های یادگیری",
  wording: "زبان و بیان مطالب", rights: "حقوق و مجوز استفاده",
};

export function assignmentPanel(path, reload) {
  const summary = h("summary", {}, "بازبینی محتوا");
  const body = h("div", { class: "stack" });
  const panel = h("details", {}, summary, body);
  panel.addEventListener("toggle", () => {
    body.replaceChildren();
    if (!panel.open) return;
    busy(summary, async () => {
      const state = await api("GET", `${path}/review`);
      if (!panel.open || !panel.isConnected) return;
      const names = h("input", { type: "search", maxlength: 100, dir: "auto" });
      const reviewer = h("select");
      const status = h("p", { role: "status" });
      const find = h("button", { type: "submit", class: "btn ghost small" }, "یافتن بازبین");
      const save = h("button", { type: "button", class: "btn ghost small", onclick: async () => {
        const reviewerId = reviewer.value || null;
        if (!await confirmAction("ثبت بازبین",
          reviewerId ? "بازبین انتخاب‌شده متن همین پیش‌نویس را در صندوق بازبینی می‌بیند."
            : "دسترسی بازبین قبلی به پیش‌نویس برداشته می‌شود.", "ثبت انتخاب") || !save.isConnected) return;
        await busy(save, async () => {
          await api("PUT", `${path}/review`, { revision: state.revision, reviewer_id: reviewerId });
          if (save.isConnected) await reload();
        });
      } }, "ثبت انتخاب");

      function choices(items) {
        const current = state.reviewer_id;
        reviewer.replaceChildren(h("option", { value: "" }, "بدون بازبین"),
          ...items.map((item) => h("option", { value: item.id }, item.display_name)),
          ...(current && !items.some((item) => item.id === current)
            ? [h("option", { value: current }, "بازبین فعلی")] : []));
        reviewer.value = current ?? "";
      }
      choices([]);
      const form = h("form", { class: "stack", onsubmit: (event) => {
        event.preventDefault();
        busy(find, async () => {
          const result = await api("POST", "/therapists/search", { q: names.value.trim() });
          if (!form.isConnected) return;
          choices(result.items);
          status.textContent = result.items.length === 0 ? "بازبین تأییدشده‌ای پیدا نشد."
            : result.count > result.items.length ? "برای محدود کردن نتایج، نام دقیق‌تری وارد کنید." : "";
        });
      } }, field("نام عمومی بازبین تأییدشده", names), find, status);
      body.append(h("p", {}, LABELS[state.status]),
        state.review_issue ? h("p", {}, "بخش پیشنهادی برای اصلاح — ", ISSUES[state.review_issue]) : "",
        form, field("بازبین پیش‌نویس", reviewer), save);
    });
  });
  return panel;
}

export async function renderPackReviews(view, identity) {
  const section = h("section", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بازبینی بسته‌های آموزشی"),
    h("a", { class: "btn ghost small", href: identity ? REVIEW_HASH : "#marketplace/learning-packs" },
      identity ? "بازگشت به درخواست‌ها" : "بازگشت به بسته‌های آموزشی")), section);
  if (!identity) {
    const load = listingPanel(section, INBOX, (item) => h("article", { class: "card stack" },
      h("h2", { dir: "auto" }, item.title), chip(LABELS[item.review_status]),
      h("a", { class: "btn ghost small", href: `${REVIEW_HASH}/${item.id}` }, "باز کردن پیش‌نویس")),
    "درخواست بازبینی فعالی ندارید.");
    await load(1);
    return;
  }
  const path = `${INBOX}/${encodeURIComponent(identity)}`;
  async function load() {
    const draft = await api("GET", path);
    if (!section.isConnected) return;
    leaveLearningPackMedia();
    const issue = h("select", {}, h("option", { value: "" }, "بدون تعیین بخش"),
      Object.entries(ISSUES).map(([value, label]) => h("option", { value }, label)));
    issue.value = draft.review_issue;
    const action = (approved, label) => h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
      const button = event.currentTarget;
      const selected = approved ? null : issue.value || null;
      if (!await confirmAction(label, approved ? "تأیید شما امکان انتشار همین نسخه را فراهم می‌کند."
        : "انتشار پیش‌نویس تا انجام اصلاح و بازبینی دوباره متوقف می‌شود.", label) || !button.isConnected) return;
      await busy(button, async () => {
        await api("PUT", path, { revision: draft.review_revision, approved, issue: selected });
        if (button.isConnected) await load();
      });
    } }, label);
    section.replaceChildren(h("article", { class: "card stack" }, h("h2", { dir: "auto" }, draft.title),
      h("p", { dir: "auto" }, draft.instructor), h("p", { dir: "auto" }, draft.description),
      h("p", { class: "learning-text", dir: "auto" }, draft.outline),
      draft.objectives.length > 0 && h("ol", {}, draft.objectives.map((objective) => h("li", { dir: "auto" }, objective))),
      h("p", { class: "learning-text", dir: "auto" }, draft.lesson_text),
      worksheetPanel(draft.worksheet_text), packAudio(draft.audio_id, `${path}/audio`),
      packVideo(draft.video_id, `${path}/video`),
      artsTopicLink(draft.arts_topic),
      sourceCitation(draft.source_resource),
      draft.worksheet_download_allowed && h("small", {}, "این نسخه اجازهٔ دانلود کاربرگ را می‌دهد."),
      chip(LABELS[draft.review_status]),
      field("بخش پیشنهادی برای اصلاح (اختیاری)", issue),
      h("div", { class: "row" }, action(true, "تأیید محتوا"), action(false, "درخواست اصلاح"))));
  }
  await load();
}
