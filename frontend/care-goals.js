import { api, busy, chip, faDateTime, faDay, faTime, field, h } from "./lib.js";
import { dayLabel, deadlineOptions } from "./planner-dates.js";

const CLINICIAN = "/therapist/care-goals";
const CLIENT = "/me/record/goals";
const PAGE_SIZE = 20;
const STATES = { active: "در حال پیگیری", reached: "به هدف رسیدیم", closed: "بسته شد" };

function goalHistory(identity) {
  const summary = h("summary", {}, "تاریخچهٔ وضعیت");
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, list);
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `/care-goals/${encodeURIComponent(identity)}/history?page=${page}`);
    if (!panel.isConnected || !panel.open || request !== latest) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("ul", { class: "docs" }, items.map((item) =>
      h("li", {}, chip(STATES[item.state]), h("time", { datetime: item.occurred_at }, faDateTime(item.occurred_at)))))
      : h("p", { class: "muted" }, "هنوز وضعیتی در تاریخچه ثبت نشده است."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, () => load());
    else {
      latest++;
      list.replaceChildren();
    }
  });
  return panel;
}

function reviewDate(value = "") {
  const select = h("select", { name: "review_on" });
  deadlineOptions(select, value);
  select.options[0].textContent = "بدون تاریخ بازبینی";
  return select;
}

export function careGoalsPanel({ therapist = false, bookingId } = {}) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const body = h("div", { class: "stack" });
  const title = "هدف‌های درمان";
  const panel = h("details", { class: "card" }, h("summary", {}, title), body);
  let current = 0;

  function latest(request) {
    return panel.isConnected && panel.open && current === request;
  }

  function goalRow(item, path, page) {
    const state = h("select", {}, Object.entries(STATES).map(([value, label]) =>
      h("option", { value, selected: value === item.state }, label)));
    const date = reviewDate(item.review_on ?? "");
    const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ وضعیت");
    const form = h("form", { class: "row" }, field("وضعیت هدف", state), field("روز بازبینی", date), save);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const request = current;
      const payload = { state: state.value };
      if (date.value !== (item.review_on ?? "")) payload.review_on = date.value || null;
      busy(save, async () => {
        await api("PUT", `${CLINICIAN}/${encodeURIComponent(item.id)}/status`, payload);
        if (latest(request)) await load(path, page);
      });
    });
    return h("li", {}, h("div", { class: "note stack" },
      h("div", { class: "row" }, chip(STATES[item.state], item.state === "reached" ? "ok" : ""),
        h("time", { datetime: item.updated_at }, faDay(item.updated_at))),
      h("p", { class: "exercise-text", dir: "auto" }, item.text),
      item.review_on && h("small", {}, "بازبینی در ", h("time", { datetime: item.review_on }, dayLabel(item.review_on))),
      goalHistory(item.id), therapist && form));
  }

  async function load(path, page) {
    const request = ++current;
    const { items, count } = await api("GET", `${path}?page=${page}`);
    if (!latest(request)) return;
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(path, target)) }, label);
    list.replaceChildren(items.length ? h("ul", { class: "docs" }, items.map((item) => goalRow(item, path, page)))
      : h("p", { class: "muted" }, "هنوز هدفی ثبت نشده است."),
      h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
        page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  async function showTherapist() {
    const request = ++current;
    const sessions = await api("GET", "/therapist/exercises/sessions");
    if (!latest(request)) return;
    if (!sessions.length) {
      body.replaceChildren(h("p", { class: "muted" }, "هنوز جلسهٔ پایان‌یافته‌ای برای ثبت هدف ندارید."));
      return;
    }
    const session = h("select", {}, sessions.map(({ booking_id, start_at }) =>
      h("option", { value: booking_id }, `${faDay(start_at)}، ${faTime(start_at)}`)));
    const text = h("textarea", { rows: 2, required: true, maxlength: 280, dir: "auto" });
    const date = reviewDate();
    const save = h("button", { type: "submit", class: "btn primary small" }, "ثبت هدف");
    const form = h("form", { class: "stack" }, field("هدف درمان", text), field("روز بازبینی", date),
      h("div", {}, save));
    const path = () => `${CLINICIAN}/${encodeURIComponent(session.value)}`;
    session.addEventListener("change", () => {
      text.value = "";
      date.value = "";
      list.replaceChildren();
      busy(session, () => load(path(), 1));
    });
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const value = text.value.trim();
      if (!value) return;
      const target = path();
      const selected = date.value;
      const payload = selected ? { text: value, review_on: selected } : { text: value };
      busy(save, async () => {
        await api("POST", target, payload);
        if (!form.isConnected || !panel.open || path() !== target) return;
        if (text.value.trim() === value) text.value = "";
        if (date.value === selected) date.value = "";
        await load(target, 1);
      });
    });
    body.replaceChildren(field("جلسهٔ پایان‌یافته", session), form, list);
    await load(path(), 1);
  }

  panel.addEventListener("toggle", () => {
    current++;
    list.replaceChildren();
    body.replaceChildren();
    if (!panel.open) return;
    const summary = panel.querySelector("summary");
    busy(summary, () => {
      if (therapist) return showTherapist();
      body.append(list);
      return load(bookingId ? `${CLINICIAN}/${encodeURIComponent(bookingId)}` : CLIENT, 1);
    });
  });
  if (bookingId) panel.open = true;
  return panel;
}
