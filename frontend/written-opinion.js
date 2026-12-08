import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";

export function writtenOpinion(referral, client, sender) {
  const path = `${referral}/written-opinion`;
  const summary = h("summary", {}, "پاسخ کتبی نظر دوم");
  const content = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", { class: "card" }, summary, content);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, load);
    else {
      latest++;
      content.replaceChildren();
    }
  });

  async function load() {
    const request = ++latest;
    const state = await api("GET", path);
    if (request !== latest || !panel.isConnected || !panel.open) return;
    const receipt = state.published_at && h("time", { datetime: state.published_at },
      `ارسال ${faDateTime(state.published_at)}`);
    if (client) {
      content.replaceChildren(receipt,
        state.text && h("p", { class: "transcript", dir: "auto" }, state.text),
        state.permitted && !state.text && h("p", {}, "در انتظار پاسخ کتبی متخصص."),
        state.share_version && shareConsent(path, state, sender, load),
        clientConsent(path, state, load));
    } else if (state.text) {
      content.replaceChildren(receipt, h("p", { class: "transcript", dir: "auto" }, state.text));
    } else {
      content.replaceChildren(receipt, state.can_publish ? specialistForm(path, load)
        : h("p", {}, receipt ? "پاسخ به مراجع فرستاده شد." : "در انتظار رضایت مراجع برای دریافت پاسخ کتبی."));
    }
  }
  return panel;
}

function shareConsent(path, state, sender, refresh) {
  const label = state.shared ? "پس گرفتن اشتراک پاسخ" : "اشتراک پاسخ با درمانگر فرستنده";
  return h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
    const button = event.currentTarget;
    const message = state.shared ? "دسترسی درمانگر بسته می‌شود. پاسخ همچنان برای شما قابل مشاهده است."
      : `${sender || "درمانگر فرستنده"} می‌تواند همین پاسخ را تا پایان مهلت این درخواست بخواند.`;
    if (!await confirmAction(label, message, label) || !button.isConnected) return;
    await busy(button, async () => {
      await api(state.shared ? "DELETE" : "PUT", `${path}/share`,
        state.shared ? undefined : { version: state.share_version });
      if (button.isConnected) await refresh();
    });
  } }, label);
}

function clientConsent(path, state, refresh) {
  const label = state.permitted ? "پس گرفتن رضایت پاسخ کتبی" : "اجازهٔ دریافت پاسخ کتبی";
  return h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
    const button = event.currentTarget;
    const message = state.permitted ? "پاسخ کتبی و اجازهٔ ارسال آن از این درخواست پاک می‌شوند."
      : "متخصص می‌تواند برای همین درخواست یک پاسخ کتبی بفرستد. فقط شما آن را تا پایان مهلت درخواست می‌بینید.";
    if (!await confirmAction(label, message, label) || !button.isConnected) return;
    await busy(button, async () => {
      await api(state.permitted ? "DELETE" : "PUT", `${path}/consent`,
        state.permitted ? undefined : { version: state.consent_version });
      if (button.isConnected) await refresh();
    });
  } }, label);
}

function specialistForm(path, refresh) {
  const text = h("textarea", { rows: 5, maxlength: 2000, required: true, dir: "auto" });
  const send = h("button", { class: "btn primary small", type: "submit" }, "ارسال پاسخ به مراجع");
  return h("form", { class: "stack", onsubmit: async (event) => {
    event.preventDefault();
    if (!await confirmAction("ارسال پاسخ کتبی", "این پاسخ در همین درخواست برای مراجع نمایش داده می‌شود.",
      "ارسال پاسخ") || !send.isConnected) return;
    await busy(send, async () => {
      await api("POST", path, { text: text.value.trim() });
      if (send.isConnected) await refresh();
    });
  } }, field("پاسخ کتبی متخصص", text), send);
}
