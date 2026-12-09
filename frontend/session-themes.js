import { api, busy, fa, h, toast } from "./lib.js";

const LABELS = {
  emotions: "احساس‌ها",
  relationships: "روابط",
  routine: "عادت‌های روزمره",
  sleep: "خواب",
  study: "تحصیل",
  work: "کار",
};

window.addEventListener("pagehide", () => {
  for (const panel of document.querySelectorAll("[data-session-themes]")) {
    panel.open = false;
    panel.querySelector("[role=status]").replaceChildren();
  }
});

function privateThemes(title, load) {
  const summary = h("summary", {}, title);
  const body = h("div", { class: "stack", role: "status" });
  const panel = h("details", { class: "card", "data-session-themes": true }, summary, body);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    body.replaceChildren();
    if (!panel.open) return;
    busy(null, async () => {
      const valid = () => panel.isConnected && panel.open && request === latest;
      const content = await load(valid);
      if (valid()) body.append(content);
    });
  });
  return panel;
}

export function sessionThemesPanel(bookingId, edit = false) {
  const path = `/bookings/${encodeURIComponent(bookingId)}/note/themes`;
  return privateThemes("موضوع‌های این جلسه", async (valid) => {
    const { themes } = await api("GET", path);
    if (!edit) return themes.length
      ? h("ul", {}, themes.map((theme) => h("li", {}, LABELS[theme])))
      : h("p", { class: "muted" }, "برای این جلسه موضوعی ثبت نشده است.");

    const inputs = Object.entries(LABELS).map(([value, label]) => {
      const input = h("input", { type: "checkbox", value, checked: themes.includes(value) });
      return h("label", {}, input, ` ${label}`);
    });
    const save = h("button", { class: "btn ghost small", type: "submit" }, "ذخیرهٔ موضوع‌ها");
    const form = h("form", { class: "stack" },
      h("p", { class: "muted" }, "موضوع‌های انتخاب‌شده در پروندهٔ همین مراجع دیده می‌شوند."),
      h("div", { class: "checks" }, inputs), h("div", {}, save));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        const chosen = [...form.querySelectorAll("input:checked")].map((input) => input.value);
        await api("PUT", path, { themes: chosen });
        if (valid()) toast("موضوع‌های جلسه ذخیره شد.", true);
      });
    });
    return form;
  });
}

export function recurringThemesPanel(bookingId) {
  const path = `/therapist/bookings/${encodeURIComponent(bookingId)}/recurring-themes`;
  return privateThemes("موضوع‌های تکرارشده در جلسه‌های اخیر", async () => {
    const themes = await api("GET", path);
    return themes.length
      ? h("ul", {}, themes.map((row) => h("li", {}, `${LABELS[row.theme]}، ${fa(row.sessions)} جلسه`)))
      : h("p", { class: "muted" }, "موضوع مشترکی در دست‌کم دو یادداشت اخیر ثبت نشده است.");
  });
}
