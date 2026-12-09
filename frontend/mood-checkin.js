import { api, busy, chip, confirmAction, fa, field, h } from "./lib.js";
import { dayLabel, shiftDay } from "./planner-dates.js";

const PATH = "/me/journal/mood";
const LABELS = { calm: "آرام", hopeful: "امیدوار", tired: "خسته", low: "دلگیر", anxious: "مضطرب" };

function moodCounts(items, end) {
  const secondStart = shiftDay(end, -6);
  const counts = new Map();
  for (const { day, label } of items) {
    const weeks = counts.get(label) ?? [0, 0];
    weeks[day < secondStart ? 0 : 1]++;
    counts.set(label, weeks);
  }
  const heading = (from, to) => h("th", { scope: "col" }, `${dayLabel(from)} تا ${dayLabel(to)}`);
  const rows = Object.entries(LABELS).filter(([label]) => counts.has(label)).map(([label, text]) =>
    h("tr", {}, h("th", { scope: "row" }, text), counts.get(label).map((count) => h("td", {}, fa(count)))));
  return h("table", { class: "mood-counts" }, h("caption", {}, "دفعات ثبت هر حال، هفته به هفته"),
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "حال ثبت‌شده"),
      heading(shiftDay(end, -13), shiftDay(end, -7)), heading(secondStart, end))),
    h("tbody", {}, rows));
}

export function moodCheckIn(openDay) {
  const body = h("div", { class: "stack planner-form" });
  const panel = h("details", { class: "card" }, h("summary", {}, "حال روزانه"), body);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(null, load);
    else clear();
  });

  function clear() {
    latest++;
    body.replaceChildren();
  }

  async function load(ending) {
    const request = ++latest;
    const query = ending ? `?ending=${encodeURIComponent(ending)}` : "";
    const { today, ending: end, items } = await api("GET", `${PATH}${query}`);
    if (!panel.isConnected || !panel.open || request !== latest) return;
    const choice = h("select", { name: "mood", required: true },
      h("option", { value: "" }, "انتخاب کنید"),
      Object.entries(LABELS).map(([value, label]) => h("option", { value }, label)));
    choice.value = items.find((item) => item.day === today)?.label ?? "";
    const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ حال امروز");
    const form = h("form", { class: "stack" }, field("امروز چه حسی دارید؟", choice),
      h("div", {}, save));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        await api("PUT", PATH, { label: choice.value });
        if (panel.isConnected && panel.open) await load();
      });
    });
    const rows = items.map((item) => {
      const remove = h("button", { class: "btn ghost small", type: "button" }, "حذف");
      remove.addEventListener("click", async () => {
        const ok = await confirmAction("پاک کردن حال ثبت‌شده", "این انتخاب از سابقهٔ شما حذف می‌شود.", "پاک کردن");
        if (!ok || !remove.isConnected) return;
        await busy(remove, async () => {
          await api("DELETE", `${PATH}/${encodeURIComponent(item.day)}`);
          if (panel.isConnected && panel.open) await load(end);
        });
      });
      const notes = h("button", { class: "btn ghost small", type: "button",
        "aria-label": `یادداشت‌های ${dayLabel(item.day)}`,
        onclick: () => openDay(item.day) }, "یادداشت‌های این روز");
      return h("li", {}, h("div", { class: "row" }, h("time", { datetime: item.day }, dayLabel(item.day)),
        chip(LABELS[item.label])), h("div", { class: "row" }, notes, remove));
    });
    const nav = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    body.replaceChildren(end === today && form,
      h("h3", {}, `${dayLabel(shiftDay(end, -13))} تا ${dayLabel(end)}`),
      items.length > 0 && moodCounts(items, end),
      rows.length ? h("ul", { class: "docs" }, rows)
        : h("p", { class: "muted" }, "هنوز حالی برای این روزها ثبت نکرده‌اید."),
      h("div", { class: "row" }, nav(shiftDay(end, -14), "روزهای قبل"),
        end < today && nav(shiftDay(end, 14), "روزهای بعد")));
  }

  return { panel, dispose() {
    panel.open = false;
    clear();
  } };
}
