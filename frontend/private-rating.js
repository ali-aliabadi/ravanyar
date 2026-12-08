import { api, busy, confirmAction, fa, field, h, toast } from "./lib.js";

const LABELS = ["خیلی ناراضی", "ناراضی", "متوسط", "راضی", "خیلی راضی"];

export async function privateRating(view, { path, title, backHref, backText, question, removeText }) {
  const body = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, title),
    h("a", { class: "btn ghost small", href: backHref }, backText)), body);
  const score = h("select", { required: true }, h("option", { value: "" }, "انتخاب امتیاز"),
    LABELS.map((label, index) => h("option", { value: index + 1 }, `${fa(index + 1)}، ${label}`)));
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ امتیاز");
  const remove = h("button", { class: "btn ghost small", type: "button", hidden: true }, "حذف امتیاز");
  const form = h("form", { class: "stack" },
    field(question, score, "امتیاز در حساب خود شما قابل مشاهده است."),
    h("div", { class: "row" }, save, remove));
  const current = await api("GET", path);
  if (!body.isConnected) return;
  score.value = current.score ?? "";
  remove.hidden = current.score === null;
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (remove.disabled) return;
    busy(save, async () => {
      await api("PUT", path, { score: Number(score.value) });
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
        remove.hidden = true;
        score.focus();
      }
    });
  });
  body.append(form);
}
