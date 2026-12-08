import { api, busy, confirmAction, field, h, toast } from "./lib.js";

const PATH = "/me/trusted-contact";

export async function renderTrustedContact(view) {
  const panel = h("section", { class: "card stack" });
  const title = h("h1", { tabindex: -1 }, "فرد مورد اعتماد");
  view.replaceChildren(h("div", { class: "hero" }, title,
    h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما")), panel);

  async function load() {
    const { number } = await api("GET", PATH);
    if (!panel.isConnected) return;
    const input = h("input", { type: "tel", dir: "ltr", autocomplete: "off", maxlength: 16, required: true });
    input.value = number ?? "";
    const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ شماره");
    const remove = number && h("button", { class: "btn ghost small", type: "button", onclick: async (event) => {
      const button = event.currentTarget;
      if (!await confirmAction("حذف شماره", "شماره از حساب خصوصی شما پاک می‌شود.", "حذف شماره")
          || !button.isConnected) return;
      await busy(button, async () => {
        await api("DELETE", PATH);
        if (panel.isConnected) await load();
      });
    } }, "حذف شماره");
    const form = h("form", { class: "stack", onsubmit: (event) => {
      event.preventDefault();
      busy(save, async () => {
        await api("PUT", PATH, { number: input.value.trim() });
        if (panel.isConnected) {
          await load();
          if (panel.isConnected) toast("شماره ذخیره شد.", true);
        }
      });
    } }, field("شمارهٔ تماس", input, "فقط شماره‌ای را وارد کنید که اجازهٔ ذخیرهٔ آن را دارید."),
    h("div", { class: "row" }, save, remove));
    panel.replaceChildren(number && h("div", {}, h("a", {
      class: "btn ghost", href: `tel:${number}`,
    }, "باز کردن شماره در برنامهٔ تماس")), form);
  }

  await load();
  if (panel.isConnected) title.focus({ preventScroll: true });
}
