import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";

export function workshopRosterChoice(identity) {
  const path = `/me/workshop-registrations/${encodeURIComponent(identity)}/roster-alias`;
  const summary = h("summary", {}, "نام نمایشی برای برگزارکننده");
  const content = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, content);
  let latest = 0;

  async function load() {
    const request = ++latest;
    const choice = await api("GET", path);
    if (!panel.isConnected || !panel.open || latest !== request) return;
    const name = h("input", { type: "text", dir: "auto", maxlength: 40, required: true });
    name.value = choice.display_name ?? "";
    const save = h("button", { type: "submit", class: "btn ghost small" }, "اشتراک نام نمایشی");
    const form = h("form", { class: "stack" },
      field("نام نمایشی", name, "این نام تا پایان همین کارگاه به برگزارکننده نشان داده می‌شود."),
      h("div", {}, save));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        await api("PUT", path, { display_name: name.value.trim(), version: choice.notice_version });
        if (panel.isConnected && panel.open) await load();
      });
    });
    const remove = h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
      const button = event.currentTarget;
      if (!await confirmAction("پس گرفتن نام نمایشی", "دسترسی برگزارکننده به این نام پایان می‌یابد.", "پس گرفتن")
        || !button.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", path);
        if (panel.isConnected && panel.open) await load();
      });
    } }, "پس گرفتن نام");
    content.replaceChildren(
      choice.display_name && h("p", { role: "status" }, h("bdi", {}, choice.display_name),
        "، ثبت شده در ", h("time", { datetime: choice.shared_at }, faDateTime(choice.shared_at))),
      choice.can_share ? form : h("p", { class: "muted" }, "مهلت اشتراک نام برای این کارگاه پایان یافته است."),
      choice.display_name && h("div", {}, remove));
  }

  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, load);
    else {
      latest++;
      content.replaceChildren();
    }
  });
  return panel;
}
