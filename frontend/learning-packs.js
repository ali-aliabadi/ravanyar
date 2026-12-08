import { api, busy, chip, confirmAction, faDate, field, h } from "./lib.js";

const CATALOG = "/learning-packs";
const ADMIN = `/admin${CATALOG}`;
const PAGE_SIZE = 20;

function card(pack, controls) {
  return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, pack.title),
    h("p", { class: "exercise-text", dir: "auto" }, pack.description),
    h("div", { class: "row" }, h("small", { dir: "auto" }, `مدرس ${pack.instructor}`),
      pack.published_at && h("small", {}, `انتشار ${faDate(pack.published_at)}`)),
    h("details", {}, h("summary", {}, "سرفصل‌ها"),
      h("p", { class: "learning-text", dir: "auto" }, pack.outline)), controls);
}

export async function renderLearningPacks(view, admin) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const editor = admin && editorialForm(load);
  let latest = 0;
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, admin ? "مدیریت بسته‌های آموزشی" : "آموزش روان‌یار"),
    h("a", { class: "btn ghost small", href: "#marketplace" }, "بازگشت به فروشگاه")), list);
  if (editor) list.before(editor.section);

  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${admin ? ADMIN : CATALOG}?page=${page}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((pack) =>
      card(pack, editor && packControls(pack, page, editor, load))))
      : h("p", { class: "muted" }, "هنوز بسته‌ای در این فهرست نیست."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  await load();
}

function editorialForm(load) {
  const title = h("input", { type: "text", dir: "auto", maxlength: 120, required: true });
  const instructor = h("input", { type: "text", dir: "auto", maxlength: 100, required: true });
  const textarea = (rows, maxlength) => h("textarea", { rows, maxlength, dir: "auto", required: true });
  const description = textarea(3, 1600);
  const outline = textarea(4, 2000);
  const lesson = textarea(8, 12000);
  const inputs = { title, instructor, description, outline, lesson_text: lesson };
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const reset = h("button", { type: "button", class: "btn ghost small", onclick: () => edit("", {}) }, "بستهٔ تازه");
  const caption = h("summary", {}, "بستهٔ تازه");
  const form = h("form", { class: "stack" }, field("نام بسته", title), field("نام عمومی مدرس", instructor),
    field("معرفی", description), field("سرفصل‌ها", outline), field("متن آموزشی", lesson,
      "از اطلاعات مراجعان یا نمونه‌های پروندهٔ واقعی استفاده نکنید."), h("div", { class: "row" }, save, reset));
  const section = h("details", { class: "card" }, caption, form);
  let identity = "";

  function edit(id, pack) {
    identity = id;
    for (const [name, input] of Object.entries(inputs)) input.value = pack[name] ?? "";
    caption.textContent = id ? "ویرایش بسته" : "بستهٔ تازه";
    section.open = true;
    title.focus();
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = identity;
    const data = Object.fromEntries(Object.entries(inputs).map(([name, input]) => [name, input.value.trim()]));
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${ADMIN}/${encodeURIComponent(id)}` : ADMIN, data);
      if (!section.isConnected) return;
      section.open = false;
      identity = "";
      form.reset();
      caption.textContent = "بستهٔ تازه";
      caption.focus();
      await load();
    });
  });
  return { section, edit };
}

function packControls(pack, page, editor, load) {
  const path = `${ADMIN}/${encodeURIComponent(pack.id)}`;
  const published = Boolean(pack.published_at);
  const label = published ? "برداشتن از فهرست" : "تأیید و انتشار معرفی";
  const publish = h("button", { type: "button", class: "btn ghost small", onclick: async (event) => {
    const button = event.currentTarget;
    const ok = await confirmAction(label, published ? "معرفی بسته از فهرست برداشته می‌شود."
      : "با تأیید شما، معرفی و سرفصل‌های بازبینی‌شده نمایش داده می‌شوند.", label);
    if (!ok || !button.isConnected) return;
    await busy(button, async () => {
      await api(published ? "DELETE" : "POST", `${path}/publish`);
      if (button.isConnected) await load(page);
    });
  } }, label);
  const edit = !published && h("button", { type: "button", class: "btn ghost small", onclick: (event) =>
    busy(event.currentTarget, async () => {
      const draft = await api("GET", path);
      if (editor.section.isConnected) editor.edit(pack.id, draft);
    }) }, "ویرایش");
  return h("div", { class: "row" }, chip(published ? "منتشرشده" : "پیش‌نویس", published ? "ok" : ""), edit, publish);
}
