import { api, busy, chip, confirmAction, fa, faDate, faDateTime, field, h } from "./lib.js";

const CATALOG = "/learning-packs";
const ADMIN = `/admin${CATALOG}`;
const PAGE_SIZE = 20;
const HASH = "#marketplace/learning-packs";
const RIGHTS = Object.freeze({ "": "ثبت نشده", original: "مالکیت حقوق انتشار روان‌یار",
  permission: "مجوز انتشار از دارندهٔ حقوق" });

function card(pack, controls) {
  return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, pack.title),
    h("p", { class: "exercise-text", dir: "auto" }, pack.description),
    h("div", { class: "row" }, h("small", { dir: "auto" }, `مدرس ${pack.instructor}`),
      pack.published_at && pack.edition > 0 && chip(`نسخهٔ ${fa(pack.edition)}`),
      pack.published_at && h("small", {}, `انتشار ${faDate(pack.published_at)}`)),
    h("details", {}, h("summary", {}, "سرفصل‌ها"),
      h("p", { class: "learning-text", dir: "auto" }, pack.outline)), controls);
}

export async function renderLearningPacks(view, admin) {
  const identity = location.hash.slice(HASH.length + 1);
  if (!admin && /^[0-9a-f-]{36}$/i.test(identity)) return renderLesson(view, identity);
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
      card(pack, editor ? packControls(pack, page, editor, load) : learnerLink(pack))))
      : h("p", { class: "muted" }, "هنوز بسته‌ای در این فهرست نیست."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  await load();
}

function learnerLink(pack) {
  return pack.free_access && h("div", { class: "row" },
    h("a", { class: "btn ghost small", href: `${HASH}/${pack.id}` }, "درس رایگان"),
    pack.free_access_days && h("small", {}, accessTerm(pack.free_access_days)));
}

function accessTerm(days) {
  return days ? `دسترسی رایگان برای ${fa(days)} روز` : "دسترسی رایگان بدون محدودیت زمانی";
}

async function renderLesson(view, identity) {
  const pack = `${CATALOG}/${encodeURIComponent(identity)}`;
  const path = `${pack}/access`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" },
    h("a", { class: "btn ghost small", href: HASH }, "بازگشت به بسته‌های آموزشی")), panel);
  async function load(focus = "") {
    const lesson = await api("GET", path);
    if (!panel.isConnected) return;
    const hasAccess = lesson.lesson_text !== null;
    const expired = !hasAccess && Boolean(lesson.expires_at);
    const changeAccess = (method, label, style) => h("button", { class: `btn ${style} small`,
      type: "button", onclick: (event) => busy(event.currentTarget, async () => {
        await api(method, path);
        if (!panel.isConnected) return;
        if (method === "DELETE") panel.querySelector(".learning-text")?.remove();
        await load("access");
      }) }, label);
    const button = hasAccess ? changeAccess("DELETE", "حذف دسترسی من", "primary")
      : changeAccess("POST", expired ? "دریافت دوبارهٔ دسترسی" : "دریافت دسترسی رایگان", "primary");
    const completion = hasAccess && h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, async () => {
        await api("PUT", `${pack}/completion`, { edition: lesson.edition, completed: !lesson.completed });
        if (panel.isConnected) await load("completion");
      }) }, lesson.completed ? "برداشتن علامت تکمیل" : "علامت‌گذاری به‌عنوان تکمیل‌شده");
    panel.replaceChildren(h("h1", { dir: "auto" }, lesson.title),
      hasAccess ? h("p", { class: "learning-text", dir: "auto" }, lesson.lesson_text)
        : h("p", {}, accessTerm(lesson.free_access_days)),
      lesson.expires_at && h("small", { class: "muted" },
        `${expired ? "پایان دسترسی در" : "دسترسی تا"} ${faDateTime(lesson.expires_at)}`),
      h("div", { class: "row" }, lesson.completed && chip("تکمیل‌شده", "ok"), completion, button,
        expired && changeAccess("DELETE", "حذف دسترسی من", "ghost")));
    if (focus === "completion" && completion) completion.focus();
    if (focus === "access") button.focus();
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
  const rights = h("select", {}, Object.entries(RIGHTS).map(([value, label]) => h("option", { value }, label)));
  const free = h("input", { type: "checkbox" });
  const duration = h("input", { type: "number", min: 1, max: 365, step: 1, disabled: true });
  const syncDuration = () => { duration.disabled = !free.checked; };
  free.addEventListener("change", syncDuration);
  const inputs = { title, instructor, description, outline, lesson_text: lesson, rights_basis: rights };
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const reset = h("button", { type: "button", class: "btn ghost small", onclick: () => edit("", {}) }, "بستهٔ تازه");
  const caption = h("summary", {}, "بستهٔ تازه");
  const form = h("form", { class: "stack" }, field("نام بسته", title), field("نام عمومی مدرس", instructor),
    field("معرفی", description), field("سرفصل‌ها", outline), field("متن آموزشی", lesson,
      "از اطلاعات مراجعان یا نمونه‌های پروندهٔ واقعی استفاده نکنید."),
    field("حقوق انتشار", rights, "پیش از انتشار، مبنای حقوق انتشار این نسخه را ثبت کنید."),
    h("div", { class: "checks" }, h("label", {}, free, "دسترسی رایگان به متن درس")),
    field("مدت دسترسی رایگان به روز", duration, "برای دسترسی بدون محدودیت، این فیلد را خالی بگذارید."),
    h("div", { class: "row" }, save, reset));
  const section = h("details", { class: "card" }, caption, form);
  let identity = "";

  function edit(id, pack) {
    identity = id;
    for (const [name, input] of Object.entries(inputs)) input.value = pack[name] ?? "";
    free.checked = Boolean(pack.free_access);
    duration.value = pack.free_access_days ?? "";
    syncDuration();
    caption.textContent = id ? "ویرایش بسته" : "بستهٔ تازه";
    section.open = true;
    title.focus();
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = identity;
    const data = Object.fromEntries(Object.entries(inputs).map(([name, input]) => [name, input.value.trim()]));
    data.free_access = free.checked;
    data.free_access_days = free.checked && duration.value ? Number(duration.value) : null;
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${ADMIN}/${encodeURIComponent(id)}` : ADMIN, data);
      if (!section.isConnected) return;
      section.open = false;
      identity = "";
      form.reset();
      syncDuration();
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
  const needsRights = !published && !pack.rights_basis;
  const label = published ? "برداشتن از فهرست" : "تأیید و انتشار معرفی";
  const publish = h("button", { type: "button", class: "btn ghost small", disabled: needsRights, onclick: async (event) => {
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
  return h("div", { class: "stack" }, h("div", { class: "row" },
    chip(published ? "منتشرشده" : "پیش‌نویس", published ? "ok" : ""), edit, publish),
    needsRights && h("small", { class: "muted" }, "برای انتشار، حقوق انتشار را در ویرایش بسته ثبت کنید."),
    pack.edition > 0 && editionHistory(path));
}

function editionHistory(path) {
  const summary = h("summary", {}, "سابقهٔ انتشار");
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, list);
  let latest = 0;
  async function load(page = 1) {
    const request = ++latest;
    const { items, count } = await api("GET", `${path}/editions?page=${page}`);
    if (request !== latest || !panel.isConnected || !panel.open) return;
    const go = (target, label) => h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(h("ul", { class: "docs" }, items.map(({ number, published_at, rights_basis }) => h("li", {},
      h("span", {}, `نسخهٔ ${fa(number)}`), h("time", { datetime: published_at }, faDate(published_at)),
      h("small", {}, RIGHTS[rights_basis ?? ""])))),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, () => load());
    else {
      latest++;
      list.replaceChildren();
    }
  });
  return panel;
}
