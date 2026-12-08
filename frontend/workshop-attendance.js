import { api, busy, field, h, toast } from "./lib.js";

export function workshopRunning(item) {
  const now = Date.now();
  return Date.parse(item.start_at) <= now && now < Date.parse(item.end_at);
}

export function attendanceCode(workshopId) {
  const body = h("div", { class: "stack" });
  const summary = h("summary", {}, "کد حضور");
  const panel = h("details", {}, summary, body);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    body.replaceChildren();
    if (!panel.open) return;
    busy(summary, async () => {
      const { code } = await api("POST", `/workshops/${encodeURIComponent(workshopId)}/attendance-code`);
      if (!panel.open || !panel.isConnected || request !== latest) return;
      body.append(h("p", {}, "این کد را به برگزارکننده بدهید."), h("code", { dir: "ltr" }, code));
    });
  });
  return panel;
}

export function attendanceForm(workshopId) {
  const code = h("input", { type: "text", dir: "ltr", required: true, maxlength: 16,
    pattern: "[a-fA-F0-9]{16}", autocomplete: "off" });
  const confirm = h("button", { type: "submit", class: "btn ghost small" }, "ثبت حضور");
  const form = h("form", { class: "stack" }, field("کد ۱۶ نویسه‌ای شرکت‌کننده", code), h("div", {}, confirm));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(confirm, async () => {
      await api("POST", `/therapist/workshops/${encodeURIComponent(workshopId)}/attendance`, { code: code.value });
      if (!form.isConnected) return;
      code.value = "";
      toast("حضور ثبت شد.", true);
      code.focus();
    });
  });
  return h("details", {}, h("summary", {}, "ثبت حضور با کد"), form);
}
