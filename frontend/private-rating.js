import { api, busy, confirmAction, fa, field, h, toast } from "./lib.js";

const LABELS = ["خیلی ناراضی", "ناراضی", "متوسط", "راضی", "خیلی راضی"];

function ratingSelect(name, required) {
  return h("select", { name, required }, h("option", { value: "" }, required ? "انتخاب امتیاز" : "بدون امتیاز"),
    LABELS.map((label, index) => h("option", { value: index + 1 }, `${fa(index + 1)}، ${label}`)));
}

export async function privateRating(view, { path, title, backHref, backText, question, removeText,
  criteria = {}, shareHref, extraAction }) {
  const body = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, title),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: backHref }, backText),
      shareHref && h("a", { class: "btn ghost small", href: shareHref }, "اشتراک امتیاز"), extraAction)), body);
  const score = ratingSelect("score", true);
  const extra = Object.entries(criteria).map(([name, label]) => ({ name, label, input: ratingSelect(name, false) }));
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ امتیاز");
  const remove = h("button", { class: "btn ghost small", type: "button", hidden: true }, "حذف امتیاز");
  const form = h("form", { class: "stack" },
    field(question, score, "امتیاز در حساب خود شما قابل مشاهده است."),
    extra.length > 0 && h("fieldset", { class: "stack" }, h("legend", {}, "امتیازهای اختیاری"),
      extra.map(({ label, input }) => field(label, input))),
    h("div", { class: "row" }, save, remove));
  const current = await api("GET", path);
  if (!body.isConnected) return;
  score.value = current.score ?? "";
  for (const { name, input } of extra) input.value = current[name] ?? "";
  remove.hidden = current.score === null;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (remove.disabled) return;
    busy(save, async () => {
      const optional = Object.fromEntries(extra.map(({ name, input }) => [name, input.value ? Number(input.value) : null]));
      await api("PUT", path, { score: Number(score.value), ...optional });
      if (form.isConnected) {
        remove.hidden = false;
        toast("امتیاز ذخیره شد.", true);
      }
    });
  });
  remove.addEventListener("click", async () => {
    const ok = await confirmAction("حذف امتیاز", removeText, "حذف امتیاز");
    if (!ok || !form.isConnected || save.disabled) return;
    await busy(remove, async () => {
      await api("DELETE", path);
      if (form.isConnected) {
        score.value = "";
        for (const { input } of extra) input.value = "";
        remove.hidden = true;
        score.focus();
      }
    });
  });
  body.append(form);
}
