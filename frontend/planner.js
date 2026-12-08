import { api, busy, chip, confirmAction, field, h } from "./lib.js";
import { currentWeek, dayLabel, deadlineOptions, shiftDay } from "./planner-dates.js";

const PATH = "/me/planner/tasks";
const PAGE_SIZE = 20;

async function renderPlanner(view) {
  const listing = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("section", { class: "card stack" });
  const toolbar = h("div", { class: "row" });
  const title = h("input", { type: "text", name: "title", maxlength: 200, required: true, dir: "auto" });
  const due = h("select", { name: "due_on" });
  const high = h("input", { type: "checkbox", name: "high" });
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ کار");
  const cancel = h("button", { class: "btn ghost small", type: "button" }, "انصراف");
  const summary = h("summary", {}, "افزودن کار شخصی");
  const form = h("form", { class: "stack planner-form" },
    field("عنوان کار", title), field("روز پایان مهلت (تهران)", due),
    h("div", { class: "checks" }, h("label", {}, high, "اولویت بالا")),
    h("div", { class: "row" }, save, cancel));
  const editor = h("details", { class: "card" }, summary, form);
  panel.append(toolbar, listing);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "برنامه‌ریز شخصی")),
    editor, panel);

  let editing = null;
  let week = "";
  let page = 1;
  let latest = 0;

  function setEditor(item) {
    editing = item?.id ?? null;
    title.value = item?.title ?? "";
    high.checked = item?.priority === "high";
    deadlineOptions(due, item?.due_on ?? "");
    summary.textContent = item ? "ویرایش کار شخصی" : "افزودن کار شخصی";
    editor.open = Boolean(item);
    if (item) title.focus();
  }
  setEditor(null);
  cancel.addEventListener("click", () => { setEditor(null); summary.focus(); });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = title.value.trim();
    if (!text) return;
    const id = editing;
    const payload = { title: text, priority: high.checked ? "high" : "normal", due_on: due.value || null };
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${PATH}/${encodeURIComponent(id)}` : PATH, payload);
      if (!panel.isConnected) return;
      if (id === editing) setEditor(null);
      await load(1);
    });
  });

  function changeWeek(next, event) {
    week = next;
    zoneControls();
    listing.replaceChildren();
    return busy(event.currentTarget, () => load(1));
  }

  function zoneControls() {
    const toggle = (label, active, selected) => h("button", {
      type: "button", class: active ? "btn primary small" : "btn ghost small",
      "aria-pressed": String(active), onclick: (event) => changeWeek(selected, event),
    }, label);
    toolbar.replaceChildren(toggle("همهٔ کارها", !week, ""), toggle("تقویم هفتگی", Boolean(week), currentWeek()));
    if (week) {
      const step = (days, label) => h("button", { type: "button", class: "btn ghost small",
        onclick: (event) => changeWeek(shiftDay(week, days), event) }, label);
      toolbar.append(h("b", {}, `${dayLabel(week)} تا ${dayLabel(shiftDay(week, 6))}`),
        step(-7, "هفتهٔ قبل"), step(7, "هفتهٔ بعد"));
    }
  }

  function taskRow(item) {
    const path = `${PATH}/${encodeURIComponent(item.id)}`;
    const status = h("button", { class: "btn ghost small", type: "button" },
      item.complete ? "بازگرداندن به انجام‌نشده" : "انجام شد");
    status.addEventListener("click", () => busy(status, async () => {
      await api("PUT", `${path}/completion`, { complete: !item.complete });
      if (panel.isConnected) await load(page);
    }));
    const edit = h("button", { class: "btn ghost small", type: "button", onclick: () => setEditor(item) }, "ویرایش");
    const remove = h("button", { class: "btn danger small", type: "button" }, "حذف");
    remove.addEventListener("click", async () => {
      if (!await confirmAction("حذف کار شخصی", "این کار برای همیشه از برنامه‌ریز حذف می‌شود.", "حذف کار")) return;
      if (!panel.isConnected) return;
      await busy(remove, async () => {
        await api("DELETE", path);
        if (!panel.isConnected) return;
        if (editing === item.id) setEditor(null);
        await load(page);
      });
    });
    return h("li", {}, h("div", { class: "note stack" },
      h("div", { class: "row" }, h("strong", { dir: "auto" }, item.title),
        item.priority === "high" && chip("اولویت بالا", "warn"),
        item.complete && chip("انجام‌شده", "ok")),
      item.due_on && h("time", { datetime: item.due_on }, dayLabel(item.due_on)),
      h("div", { class: "row" }, status, edit, remove)));
  }

  async function load(number) {
    const request = ++latest;
    const query = new URLSearchParams({ page: String(number) });
    if (week) query.set("week", week);
    const { items, count } = await api("GET", `${PATH}?${query}`);
    if (request !== latest || !panel.isConnected) return;
    if (number > 1 && (number - 1) * PAGE_SIZE >= count) return load(number - 1);
    page = number;
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    listing.replaceChildren(items.length ? h("ul", { class: "docs" }, items.map(taskRow))
      : h("p", { class: "muted" }, week ? "کاری برای این هفته ثبت نشده است." : "هنوز کاری ثبت نکرده‌اید."),
    h("div", { class: "row" }, number > 1 && go(number - 1, "صفحهٔ قبل"),
      number * PAGE_SIZE < count && go(number + 1, "صفحهٔ بعد")));
  }

  zoneControls();
  await load(1);
}

export const plannerTab = { id: "planner", label: "برنامه‌ریز", render: renderPlanner };
