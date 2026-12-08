import { api, busy, chip, confirmAction, field, h } from "./lib.js";

const ADMIN = "/admin/workplace-programs";
const SIZE = 20;

export function renderWorkplaceGuide(view) {
  const code = h("input", { type: "text", dir: "ltr", maxlength: 64, minlength: 32,
    required: true, autocomplete: "off", spellcheck: "false" });
  const open = h("button", { type: "submit", class: "btn primary small" }, "باز کردن برنامه");
  const form = h("form", { class: "card stack" }, field("کد دعوت برنامهٔ محل کار", code), h("div", {}, open));
  const result = h("div", { "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "برنامهٔ محل کار"),
    h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما")), form, result);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const invitation = code.value.trim();
    result.replaceChildren();
    busy(open, async () => {
      const program = await api("POST", "/workplace-programs/open", { code: invitation });
      if (!form.isConnected) return;
      code.value = "";
      const title = h("h2", { tabindex: -1, dir: "auto" }, program.title);
      result.replaceChildren(h("section", { class: "card stack" }, title,
        h("p", { class: "learning-text", dir: "auto" }, program.overview),
        h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: "#workshops" }, "کارگاه‌های آموزشی"),
          h("a", { class: "btn ghost small", href: "#find" }, "یافتن درمانگر"))));
      title.focus();
    });
  });
}

async function renderAdmin(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const issued = h("div", { "aria-live": "polite" });
  const title = h("input", { maxlength: 120, required: true, dir: "auto" });
  const overview = h("textarea", { rows: 4, maxlength: 1600, required: true, dir: "auto" });
  const save = h("button", { type: "submit", class: "btn primary small" }, "ساخت کد دعوت");
  const form = h("form", { class: "stack" }, field("نام برنامه", title), field("معرفی آموزشی", overview,
    "فقط متن آموزشی بنویسید. نام کارکنان، اطلاعات سازمانی محرمانه یا جزئیات پرونده‌ها را وارد نکنید."), h("div", {}, save));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "برنامه‌های محل کار")),
    h("details", { class: "card" }, h("summary", {}, "برنامهٔ تازه"), form), issued, list);
  let latest = 0;
  let shown = null;

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = { title: title.value.trim(), overview: overview.value.trim() };
    busy(save, async () => {
      const invite = await api("POST", ADMIN, payload);
      if (!form.isConnected) return;
      form.reset();
      shown = invite.id;
      const code = h("input", { type: "text", dir: "ltr", readonly: true, value: invite.code });
      issued.replaceChildren(h("section", { class: "card" }, field("کد دعوت", code,
        "کد فقط در زمان ایجاد نمایش داده می‌شود. آن را در اختیار افراد دعوت‌شده قرار دهید.")));
      code.select();
      await load();
    });
  });

  function row(item, page) {
    const label = "غیرفعال کردن کد";
    const retire = !item.retired_at && h("button", { class: "btn ghost small", type: "button",
      onclick: async (event) => {
        const button = event.currentTarget;
        if (!await confirmAction(label, "این کد دیگر برنامه را باز نمی‌کند.", label) || !button.isConnected) return;
        await busy(button, async () => {
          await api("DELETE", `${ADMIN}/${encodeURIComponent(item.id)}/invite`);
          if (shown === item.id) {
            issued.replaceChildren();
            shown = null;
          }
          if (list.isConnected) await load(page);
        });
      } }, label);
    return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, item.title),
      h("p", { class: "learning-text", dir: "auto" }, item.overview),
      h("div", { class: "row" }, chip(item.retired_at ? "غیرفعال" : "کد فعال", item.retired_at ? "off" : "ok"), retire));
  }

  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${ADMIN}?page=${page}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((item) => row(item, page)))
      : h("p", { class: "muted" }, "هنوز برنامه‌ای ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  await load();
}

export const workplaceAdminTab = { id: "workplace", label: "برنامه‌های محل کار", render: renderAdmin };
