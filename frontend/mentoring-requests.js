import { api, busy, chip, confirmAction, faDateTime, h } from "./lib.js";
import { MENTORING_TOPICS } from "./academic-mentors.js";

const STATUS = {
  pending: ["در انتظار پاسخ", "warn"], accepted: ["آمادگی برای جلسه", "ok"],
  declined: ["رد شده", "off"], withdrawn: ["پس‌گرفته‌شده", "off"],
};
const SIZE = 20;

export async function renderMentoringRequests(view, role) {
  const inbox = role === "therapist";
  const path = inbox ? "/therapist/mentoring-requests" : "/me/mentoring-requests";
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "درخواست‌های آموزشی"),
    h("p", {}, "پاسخ راهنما آمادگی اولیه برای جلسه را نشان می‌دهد."),
    h("a", { class: "btn ghost small", href: "#guide/mentors" }, "فهرست راهنمایان آموزشی")), panel);
  let latest = 0;
  function actions(item, page) {
    const target = `${path}/${encodeURIComponent(item.id)}`;
    if (inbox && item.status === "pending") {
      const reply = (accepted, label) => h("button", { class: "btn ghost small", type: "button",
        onclick: (event) => busy(event.currentTarget, async () => {
          await api("POST", `${target}/reply`, { accepted });
          if (panel.isConnected) await load(page);
        }) }, label);
      return h("div", { class: "row" }, reply(true, "اعلام آمادگی"), reply(false, "رد درخواست"));
    }
    if (!inbox && (item.status === "pending" || item.status === "accepted")) {
      const label = "پس گرفتن درخواست";
      return h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction(label, "درخواست از فهرست فعال خارج می‌شود.", label) || !button.isConnected) return;
        await busy(button, async () => {
          await api("DELETE", target);
          if (panel.isConnected) await load(page);
        });
      } }, label);
    }
  }
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (request !== latest || !panel.isConnected) return;
    const rows = items.map((item) => h("li", {}, h("div", { class: "meta" },
      h("strong", {}, MENTORING_TOPICS[item.topic]), item.mentor_name && h("small", {}, item.mentor_name),
      h("time", { datetime: item.created_at }, faDateTime(item.created_at))),
    chip(...STATUS[item.status]), actions(item, page)));
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    panel.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز درخواستی ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}
