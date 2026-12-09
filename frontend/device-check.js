import { h } from "./lib.js";

function deviceCheck(kind, label, signal) {
  const result = h("small", { class: "muted", role: "status" });
  const button = h("button", { class: "btn ghost", type: "button" }, `تست ${label}`);
  button.addEventListener("click", async () => {
    button.disabled = true;
    result.textContent = "در حال بررسی دسترسی…";
    let message;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ [kind]: true });
      stream.getTracks().forEach((track) => track.stop());
      message = `دسترسی به ${label} برقرار شد.`;
    } catch {
      message = `دسترسی به ${label} ممکن نشد. اجازهٔ مرورگر و اتصال دستگاه را بررسی کنید.`;
    } finally {
      button.disabled = false;
    }
    if (!signal?.aborted && result.isConnected) result.textContent = message;
  });
  return h("div", {}, button, result);
}

export function deviceChecks(signal) {
  return h("div", { class: "stack" }, deviceCheck("video", "دوربین", signal),
    deviceCheck("audio", "میکروفون", signal));
}
