import { api, busy, confirmAction, field, h, toast } from "./lib.js";

export function journalTranscription(path, version, applyDraft) {
  const endpoint = `${path}/transcription`;
  const start = h("button", { class: "btn ghost small", type: "button" }, "تبدیل آزمایشی صدا به متن");
  const cancel = h("button", { class: "btn ghost small", type: "button", hidden: true }, "لغو تبدیل");
  const status = h("p", { class: "muted", role: "status", hidden: true });
  const draft = h("textarea", { readonly: true, rows: 4, dir: "auto" });
  const apply = h("button", { class: "btn ghost small", type: "button" }, "افزودن به متن خصوصی");
  const result = h("div", { class: "stack", hidden: true }, field("پیش‌نویس تبدیل صدا", draft), apply);
  const panel = h("div", { class: "stack" }, h("div", { class: "row" }, start, cancel), status, result);
  let attempt;

  function clear() {
    attempt = undefined;
    start.hidden = false;
    cancel.hidden = true;
    result.hidden = true;
    draft.value = "";
    status.hidden = true;
  }

  async function revoke() {
    const receipt = attempt?.id;
    clear();
    if (receipt) await api("DELETE", `${endpoint}/${receipt}`);
  }

  start.addEventListener("click", () => busy(start, async () => {
    const agreed = await confirmAction("ارسال این صدای آزمایشی به Gemini",
      "فقط همین فایل صوتی آزمایشی برای تبدیل به متن به سرویس Gemini شرکت Google فرستاده می‌شود. " +
      "متن به‌صورت پیش‌نویس نمایش داده می‌شود و ذخیرهٔ آن به انتخاب شماست. " +
      "لغو، پیش‌نویس را حذف می‌کند اما صدایی را که قبلاً فرستاده شده پس نمی‌گیرد.",
      "رضایت و تبدیل همین صدا");
    if (!agreed || !panel.isConnected) return;
    const request = {};
    attempt = request;
    start.hidden = true;
    cancel.hidden = false;
    status.textContent = "در حال تبدیل صدای آزمایشی…";
    status.hidden = false;
    try {
      const { id } = await api("POST", endpoint, { version });
      request.id = id;
      if (attempt !== request) {
        await api("DELETE", `${endpoint}/${id}`).catch(() => null);
        return;
      }
      const { body } = await api("POST", `${endpoint}/${id}`);
      if (attempt !== request) return;
      if (!body) {
        clear();
        status.textContent = "متنی از این صدا به دست نیامد.";
        status.hidden = false;
        return;
      }
      draft.value = body;
      result.hidden = false;
      status.textContent = "پیش‌نویس آماده است. می‌توانید آن را به متن خصوصی اضافه و ویرایش کنید.";
    } catch (error) {
      if (attempt !== request) return;
      await revoke().catch(() => null);
      throw error;
    }
  }));
  cancel.addEventListener("click", () => busy(cancel, async () => {
    await revoke();
    if (panel.isConnected) toast("درخواست و پیش‌نویس لغو شد.", true);
  }));
  apply.addEventListener("click", () => {
    if (applyDraft(draft.value)) clear();
  });
  return { panel, dispose: () => { void revoke().catch(() => null); } };
}
