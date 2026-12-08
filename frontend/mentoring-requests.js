import { api, busy, chip, confirmAction, download, faDateTime, faDay, faTime, field, h, tehranIso } from "./lib.js";
import { MENTORING_TOPICS } from "./academic-mentors.js";
import { renderCall } from "./call.js";
import { renderMentoringFeedback } from "./mentoring-feedback.js";

const STATUS = {
  pending: ["در انتظار پاسخ", "warn"], accepted: ["آمادگی برای جلسه", "ok"],
  declined: ["رد شده", "off"], withdrawn: ["پس‌گرفته‌شده", "off"],
  ended: ["زمان جلسه گذشته است", "off"],
};
const SIZE = 20;
const MENTORING_HASH = "guide/mentoring-requests";

export async function renderMentoringRequests(view, role) {
  const [, , screen, identity] = location.hash.split("/");
  if (screen === "call" && identity) return renderCall(view, identity, MENTORING_HASH, { academic: true });
  if (screen === "feedback" && identity) return renderMentoringFeedback(view, identity, role === "therapist");
  const inbox = role === "therapist";
  const path = inbox ? "/therapist/mentoring-requests" : "/me/mentoring-requests";
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "درخواست‌های آموزشی"),
    h("a", { class: "btn ghost small", href: "#guide/mentors" }, "فهرست راهنمایان آموزشی")), panel);
  let latest = 0;
  function actions(item, page) {
    const target = `${path}/${encodeURIComponent(item.id)}`;
    if (item.status === "ended") return;
    if (inbox && item.status === "pending") {
      const reply = (accepted, label) => h("button", { class: "btn ghost small", type: "button",
        onclick: (event) => busy(event.currentTarget, async () => {
          await api("POST", `${target}/reply`, { accepted });
          if (panel.isConnected) await load(page);
        }) }, label);
      return h("div", { class: "row" }, reply(true, "اعلام آمادگی"), reply(false, "رد درخواست"));
    }
    if (inbox && item.confirmed_at) {
      return scheduleAction("لغو زمان جلسه", "زمان تأییدشده لغو می‌شود. می‌توانید زمان دیگری پیشنهاد دهید.",
        `${target}/cancel-confirmation`, item.proposed_start, () => panel.isConnected && load(page));
    }
    if (inbox && item.status === "accepted") {
      return proposalForm(item.proposed_start, `${target}/proposal`, async () => {
        if (panel.isConnected) await load(page);
      });
    }
    if (!inbox && (item.status === "pending" || item.status === "accepted")) {
      const label = "پس گرفتن درخواست";
      const withdraw = h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction(label, "درخواست از فهرست فعال خارج می‌شود.", label) || !button.isConnected) return;
        await busy(button, async () => {
          await api("DELETE", target);
          if (panel.isConnected) await load(page);
        });
      } }, label);
      const canConfirm = !item.confirmed_at && Date.parse(item.proposed_start) > Date.now();
      const confirm = canConfirm && scheduleAction("تأیید زمان جلسه",
        "زمان پیشنهادی را برای جلسهٔ آموزشی ۳۰ دقیقه‌ای تأیید می‌کنید؟",
        `${target}/confirmation`, item.proposed_start, () => panel.isConnected && load(page));
      return h("div", { class: "row" }, confirm, withdraw);
    }
  }
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (request !== latest || !panel.isConnected) return;
    const rows = items.map((item) => h("li", {}, h("div", { class: "meta" },
      h("strong", {}, MENTORING_TOPICS[item.topic]), item.mentor_name && h("small", {}, item.mentor_name),
      h("time", { datetime: item.created_at }, faDateTime(item.created_at)),
      item.proposed_start && h("time", { datetime: item.proposed_start },
        `${faDay(item.proposed_start)}، ساعت ${faTime(item.proposed_start)} تهران`)),
    item.confirmed_at && item.status !== "ended" ? chip("زمان تأییدشده", "ok") : chip(...STATUS[item.status]),
    item.confirmed_at && Date.parse(item.proposed_start) > Date.now() && calendarButton(item.id),
    item.confirmed_at && callLink(item),
    item.status === "ended" && h("a", { class: "btn ghost small",
      href: `#${MENTORING_HASH}/feedback/${encodeURIComponent(item.id)}` }, "بازخورد آموزشی"),
    actions(item, page)));
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز درخواستی ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}

function callLink(item) {
  const start = Date.parse(item.proposed_start);
  const now = Date.now();
  if (now >= start - 5 * 60_000 && now < start + 30 * 60_000) {
    return h("a", { class: "btn primary small", href: `#${MENTORING_HASH}/call/${encodeURIComponent(item.id)}` },
      "ورود به جلسهٔ آموزشی");
  }
  if (start > now) return h("small", { class: "muted" }, "ورود از ۵ دقیقه پیش از آغاز جلسه ممکن است.");
}

function calendarButton(identity) {
  const path = `/mentoring-requests/${encodeURIComponent(identity)}/calendar`;
  return h("div", { class: "meta" }, h("button", { class: "btn ghost small", type: "button",
    onclick: (event) => busy(event.currentTarget, () => download(path, "academic-session.ics")) }, "افزودن به تقویم"),
  h("small", {}, "در صورت لغو، رویداد را از تقویم خود پاک کنید."));
}

function scheduleAction(label, message, path, start, refresh) {
  return h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
    const button = event.currentTarget;
    if (!await confirmAction(label, message, label) || !button.isConnected) return;
    await busy(button, async () => {
      await api("POST", path, { start_at: start });
      await refresh();
    });
  } }, label);
}

function proposalForm(existing, path, refresh) {
  const start = h("input", { type: "datetime-local", required: true });
  const save = h("button", { class: "btn ghost small", type: "submit" }, "ارسال زمان پیشنهادی");
  const clear = existing && h("button", { class: "btn ghost small", type: "button",
    onclick: (event) => busy(event.currentTarget, () => send(null)) }, "حذف زمان پیشنهادی");
  async function send(value) {
    await api("PUT", path, { start_at: value });
    await refresh();
  }
  return h("details", {}, h("summary", {}, existing ? "تغییر زمان پیشنهادی" : "پیشنهاد زمان"),
    h("form", { class: "stack", onsubmit: (event) => {
      event.preventDefault();
      const value = start.value;
      busy(save, () => send(tehranIso(value.slice(0, 10), value.slice(11, 16))));
    } }, field("زمان پیشنهادی (تهران)", start), h("div", { class: "row" }, save, clear)));
}
