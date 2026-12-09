import { api, busy, chip, confirmAction, fa, faDate, faDateTime, field, h } from "./lib.js";
import { PACK_PURCHASES, packCheckout, renderPackPurchase, renderPackPurchases } from "./learning-pack-checkout.js";
import { revenuePreview } from "./demo-revenue.js";
import { REVIEW_HASH, assignmentPanel, renderPackReviews } from "./learning-pack-reviews.js";
import { worksheetPanel } from "./learning-pack-worksheet.js";
import { leaveLearningPackMedia, PACK_AUDIO, PACK_VIDEO, packAudio, packVideo } from "./learning-pack-media.js";
import { ARTS_TOPICS, artsTopicLink } from "./arts.js";
import { sourceCitation } from "./explore.js";

const CATALOG = "/learning-packs";
const ADMIN = `/admin${CATALOG}`;
const PAGE_SIZE = 20;
const HASH = "#marketplace/learning-packs";
const RIGHTS = Object.freeze({ "": "ثبت نشده", original: "مالکیت حقوق انتشار روان‌یار",
  permission: "مجوز انتشار از دارندهٔ حقوق" });
const FEEDBACK_BANDS = {
  collecting: "بازخورد این نسخه هنوز در حال جمع‌آوری است.",
  suppressed: "برای نمایش نتیجه، تعداد پاسخ‌ها در هر دو گروه باید به حداقل برسد.",
  mostly_helpful: "بیشتر پاسخ‌دهندگان، درس را مفید دانستند.",
  mixed: "نظر پاسخ‌دهندگان دربارهٔ مفید بودن درس متفاوت بود.",
  mostly_unhelpful: "بیشتر پاسخ‌دهندگان، درس را مفید ندانستند.",
};
const offerTerms = ({ price_rial, paid_access_days }) =>
  `${price_rial.toLocaleString("fa-IR")} ریال برای ${fa(paid_access_days)} روز دسترسی`;

function objectiveList(objectives) {
  return objectives?.length > 0 && h("div", {},
    h("strong", {}, "هدف‌های یادگیری"),
    h("ol", {}, objectives.map((objective) => h("li", { dir: "auto" }, objective))));
}

function reviewDate(value) {
  return value && h("small", {},
    "بازبینی محتوا در ", h("time", { datetime: value }, faDate(value)));
}

function card(pack, controls) {
  return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, pack.title),
    h("p", { class: "exercise-text", dir: "auto" }, pack.description),
    h("div", { class: "row" }, h("small", { dir: "auto" }, `مدرس ${pack.instructor}`),
      pack.published_at && pack.edition > 0 && chip(`نسخهٔ ${fa(pack.edition)}`),
      pack.published_at && h("small", {}, `انتشار ${faDate(pack.published_at)}`),
      pack.published_at && reviewDate(pack.reviewed_at)),
    pack.price_rial && h("p", {}, offerTerms(pack)),
    objectiveList(pack.objectives),
    h("details", {}, h("summary", {}, "سرفصل‌ها"),
      h("p", { class: "learning-text", dir: "auto" }, pack.outline)), controls);
}

export async function renderLearningPacks(view, { admin, client, therapist, sandbox, liveVerification }) {
  const identity = location.hash.slice(HASH.length + 1);
  const selectedTopic = identity.startsWith("topics/") ? identity.slice(7) : "";
  const topic = !admin && Object.hasOwn(ARTS_TOPICS, selectedTopic) ? selectedTopic : "";
  if (therapist && identity === "reviews") return renderPackReviews(view);
  if (therapist && /^reviews\/[0-9a-f-]{36}$/i.test(identity)) return renderPackReviews(view, identity.slice(8));
  if (client && identity === "purchases") return renderPackPurchases(view);
  if (client && identity.startsWith("purchases/")) {
    const [, purchase, action] = identity.split("/");
    if (/^[0-9a-f-]{36}$/i.test(purchase)) return renderPackPurchase(view, purchase, {
      sandbox, liveVerification, fromGateway: action === "return",
      cancelled: action === "cancelled", showLesson: action === "lesson",
    });
  }
  if (!admin && /^[0-9a-f-]{36}$/i.test(identity)) return renderLesson(view, identity, client);
  const list = h("div", { class: "stack", "aria-live": "polite" });
  const editor = admin && editorialForm(load);
  let latest = 0;
  view.replaceChildren(h("div", { class: "hero" },
    h("h1", {}, admin ? "مدیریت بسته‌های آموزشی" : topic ? `بسته‌های آموزشی · ${ARTS_TOPICS[topic]}` : "آموزش روان‌یار"),
    h("div", { class: "row" },
      h("a", { class: "btn ghost small", href: "#marketplace" }, "بازگشت به فروشگاه"),
      topic && h("a", { class: "btn ghost small", href: HASH }, "همهٔ بسته‌های آموزشی"),
      artsTopicLink(topic),
      client && h("a", { class: "btn ghost small", href: PACK_PURCHASES }, "خریدهای من"),
      therapist && h("a", { class: "btn ghost small", href: REVIEW_HASH }, "درخواست‌های بازبینی"))), list);
  if (editor) list.before(editor.section);

  async function load(page = 1) {
    const request = ++latest;
    const query = new URLSearchParams({ page });
    if (topic) query.set("arts_topic", topic);
    const { items, count } = await api("GET", `${admin ? ADMIN : CATALOG}?${query}`);
    if (request !== latest || !list.isConnected) return;
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(items.length ? h("div", { class: "directory-grid" }, items.map((pack) =>
      card(pack, editor ? packControls(pack, page, editor, load) : learnerLink(pack, client))))
      : h("p", { class: "muted" }, "هنوز بسته‌ای در این فهرست نیست."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  await Promise.all([load(), editor && editor.loadSources()]);
}

function learnerLink(pack, client) {
  if (client && (pack.live_checkout_available || pack.sandbox_checkout_available || pack.demo_checkout_available)) {
    return packCheckout(pack, offerTerms(pack));
  }
  if (client && pack.price_rial) return h("p", { class: "muted" }, "خرید آنلاین هنوز فعال نیست.");
  return pack.free_access && h("div", { class: "row" },
    h("a", { class: "btn ghost small", href: `${HASH}/${pack.id}` }, "درس رایگان"),
    pack.free_access_days && h("small", {}, accessTerm(pack.free_access_days)));
}

function accessTerm(days) {
  return days ? `دسترسی رایگان برای ${fa(days)} روز` : "دسترسی رایگان بدون محدودیت زمانی";
}

function anonymousFeedback(path, edition) {
  const body = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, h("summary", {}, "بازخورد ناشناس دربارهٔ درس"), body);
  const saved = () => h("p", { role: "status" }, "پاسخ ناشناس ثبت شد.");
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    body.replaceChildren();
    if (!panel.open) return;
    busy(null, async () => {
      const state = await api("GET", path);
      if (!panel.isConnected || !panel.open || request !== latest) return;
      if (state.edition !== edition) {
        body.append(h("p", {}, "نسخهٔ درس تغییر کرده است. صفحه را دوباره باز کنید."));
        return;
      }
      if (state.submitted) {
        body.append(saved());
        return;
      }
      const answer = h("select", { name: "helpful", required: true }, h("option", { value: "" }, "انتخاب کنید"),
        h("option", { value: "yes" }, "مفید بود"), h("option", { value: "no" }, "مفید نبود"));
      const send = h("button", { class: "btn ghost small", type: "submit" }, "ثبت پاسخ ناشناس");
      const form = h("form", { class: "stack" },
        field("آیا این درس برای یادگیری شما مفید بود؟", answer),
        h("p", { class: "muted" }, "پاسخ به شمارش گروهی اضافه می‌شود. پس گرفتن پاسخ پس از ثبت ممکن نیست."),
        h("div", {}, send));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        if (!answer.value) return;
        busy(send, async () => {
          await api("POST", path, { edition, version: state.version, helpful: answer.value === "yes" });
          if (form.isConnected) body.replaceChildren(saved());
        });
      });
      body.append(form);
    });
  });
  return panel;
}

async function renderLesson(view, identity, client) {
  const pack = `${CATALOG}/${encodeURIComponent(identity)}`;
  const path = `${pack}/access`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" },
    h("a", { class: "btn ghost small", href: HASH }, "بازگشت به بسته‌های آموزشی")), panel);
  async function load(focus = "") {
    const lesson = await api("GET", path);
    if (!panel.isConnected) return;
    leaveLearningPackMedia();
    const hasAccess = lesson.lesson_text !== null;
    const expired = !hasAccess && Boolean(lesson.expires_at);
    const changeAccess = (method, label, style) => h("button", { class: `btn ${style} small`,
      type: "button", onclick: (event) => busy(event.currentTarget, async () => {
        await api(method, path);
        if (!panel.isConnected) return;
        if (method === "DELETE") {
          leaveLearningPackMedia();
          panel.querySelector("[data-lesson-content]")?.remove();
        }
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
      hasAccess ? h("div", { class: "stack", "data-lesson-content": "" },
        h("p", { class: "learning-text", dir: "auto" }, lesson.lesson_text),
        worksheetPanel(lesson.worksheet_text,
          lesson.worksheet_download_allowed && `${path}/worksheet?edition=${lesson.edition}`),
        packAudio(lesson.audio_id, `${path}/audio?edition=${lesson.edition}`),
        packVideo(lesson.video_id, `${path}/video?edition=${lesson.edition}`), artsTopicLink(lesson.arts_topic),
        sourceCitation(lesson.source_resource))
        : h("p", {}, accessTerm(lesson.free_access_days)),
      lesson.expires_at && h("small", { class: "muted" },
        `${expired ? "پایان دسترسی در" : "دسترسی تا"} ${faDateTime(lesson.expires_at)}`),
      h("div", { class: "row" }, lesson.completed && chip("تکمیل‌شده", "ok"), completion, button,
        expired && changeAccess("DELETE", "حذف دسترسی من", "ghost")),
      client && lesson.anonymous_feedback_available && anonymousFeedback(`${pack}/anonymous-feedback`, lesson.edition));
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
  const objectives = h("textarea", { rows: 4, maxlength: 704, dir: "auto" });
  const lesson = textarea(8, 12000);
  const worksheet = h("textarea", { rows: 5, maxlength: 6000, dir: "auto" });
  const worksheetDownload = h("input", { type: "checkbox", disabled: true });
  const audio = h("select", {}, h("option", { value: "" }, "بدون صوت"),
    Object.entries(PACK_AUDIO).map(([value, label]) => h("option", { value }, label)));
  const video = h("select", {}, h("option", { value: "" }, "بدون ویدئو"),
    Object.entries(PACK_VIDEO).map(([value, label]) => h("option", { value }, label)));
  const artsTopic = h("select", {}, h("option", { value: "" }, "بدون موضوع هنری"),
    Object.entries(ARTS_TOPICS).map(([value, label]) => h("option", { value }, label)));
  const source = h("select", { disabled: true }, h("option", { value: "" }, "بدون منبع"));
  const rights = h("select", {}, Object.entries(RIGHTS).map(([value, label]) => h("option", { value }, label)));
  const free = h("input", { type: "checkbox" });
  const duration = h("input", { type: "number", min: 1, max: 365, step: 1, disabled: true });
  const price = h("input", { type: "number", min: 1000, max: 10 ** 12, step: 1 });
  const paidDays = h("input", { type: "number", min: 1, max: 365, step: 1, disabled: true });
  const syncTerms = () => {
    duration.disabled = !free.checked;
    price.disabled = free.checked;
    paidDays.disabled = free.checked || !price.value;
    paidDays.required = !paidDays.disabled;
  };
  const syncDownload = () => {
    worksheetDownload.disabled = !worksheet.value.trim();
    if (worksheetDownload.disabled) worksheetDownload.checked = false;
  };
  free.addEventListener("change", syncTerms);
  price.addEventListener("input", syncTerms);
  worksheet.addEventListener("input", syncDownload);
  const inputs = { title, instructor, description, outline, lesson_text: lesson,
    worksheet_text: worksheet, audio_id: audio, video_id: video, arts_topic: artsTopic, rights_basis: rights };
  const save = h("button", { type: "submit", class: "btn primary small" }, "ذخیرهٔ پیش‌نویس");
  const reset = h("button", { type: "button", class: "btn ghost small", onclick: () => edit("", {}) }, "بستهٔ تازه");
  const caption = h("summary", {}, "بستهٔ تازه");
  const form = h("form", { class: "stack" }, field("نام بسته", title), field("نام عمومی مدرس", instructor),
    field("معرفی", description), field("سرفصل‌ها", outline),
    field("هدف‌های یادگیری", objectives, "هر هدف را در یک خط بنویسید. حداکثر پنج خط و ۱۴۰ نویسه برای هر هدف."),
    field("متن آموزشی", lesson,
      "از اطلاعات مراجعان یا نمونه‌های پروندهٔ واقعی استفاده نکنید."),
    field("متن کاربرگ تمرین", worksheet),
    h("div", { class: "checks" }, h("label", {}, worksheetDownload, "اجازهٔ دانلود کاربرگ")),
    field("تمرین صوتی", audio),
    field("تمرین ویدئویی", video),
    field("موضوع مرتبط در هنر و روان‌شناسی", artsTopic),
    field("منبع از اکسپلور", source),
    field("حقوق انتشار", rights, "پیش از انتشار، مبنای حقوق انتشار این نسخه را ثبت کنید."),
    h("div", { class: "checks" }, h("label", {}, free, "دسترسی رایگان به متن درس")),
    field("مدت دسترسی رایگان به روز", duration, "برای دسترسی بدون محدودیت، این فیلد را خالی بگذارید."),
    field("قیمت به ریال", price, "برای انتشار تنها معرفی بسته، قیمت را خالی بگذارید."),
    field("مدت دسترسی طرح پولی به روز", paidDays),
    h("div", { class: "row" }, save, reset));
  const section = h("details", { class: "card" }, caption, form);
  let identity = "";
  let sources = null;

  function setSource(value) {
    const options = (sources ?? []).map((item) => h("option", { value: item.id }, item.title));
    if (value && !sources?.some((item) => item.id === value)) {
      options.push(h("option", { value }, sources ? "منبع فعلی از فهرست برداشته شده" : "منبع فعلی"));
    }
    source.replaceChildren(h("option", { value: "" }, "بدون منبع"), ...options);
    source.value = value;
    source.disabled = sources === null;
  }

  async function loadSources() {
    sources = await api("GET", "/resources").catch(() => null);
    if (section.isConnected) setSource(source.value);
  }

  function edit(id, pack) {
    identity = id;
    for (const [name, input] of Object.entries(inputs)) input.value = pack[name] ?? "";
    objectives.value = (pack.objectives ?? []).join("\n");
    free.checked = Boolean(pack.free_access);
    worksheetDownload.checked = Boolean(pack.worksheet_download_allowed);
    setSource(pack.source_id ?? "");
    duration.value = pack.free_access_days ?? "";
    price.value = pack.price_rial ?? "";
    paidDays.value = pack.paid_access_days ?? "";
    syncTerms();
    syncDownload();
    caption.textContent = id ? "ویرایش بسته" : "بستهٔ تازه";
    section.open = true;
    title.focus();
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const id = identity;
    const data = Object.fromEntries(Object.entries(inputs).map(([name, input]) => [name, input.value.trim()]));
    data.objectives = objectives.value.split("\n").map((line) => line.trim()).filter(Boolean);
    data.worksheet_download_allowed = worksheetDownload.checked;
    if (!source.disabled) data.source_id = source.value;
    data.free_access = free.checked;
    data.free_access_days = free.checked && duration.value ? Number(duration.value) : null;
    data.price_rial = !price.disabled && price.value ? Number(price.value) : null;
    data.paid_access_days = !paidDays.disabled ? Number(paidDays.value) : null;
    busy(save, async () => {
      await api(id ? "PUT" : "POST", id ? `${ADMIN}/${encodeURIComponent(id)}` : ADMIN, data);
      if (!section.isConnected) return;
      section.open = false;
      identity = "";
      form.reset();
      setSource("");
      syncTerms();
      syncDownload();
      caption.textContent = "بستهٔ تازه";
      caption.focus();
      await load();
    });
  });
  return { section, edit, loadSources };
}

function packControls(pack, page, editor, load) {
  const path = `${ADMIN}/${encodeURIComponent(pack.id)}`;
  const published = Boolean(pack.published_at);
  const needsRights = !published && !pack.rights_basis;
  const needsReview = !published && Boolean(pack.review_status) && pack.review_status !== "approved";
  const label = published ? "برداشتن از فهرست" : "تأیید و انتشار معرفی";
  const publish = h("button", { type: "button", class: "btn ghost small", disabled: needsRights || needsReview, onclick: async (event) => {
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
  const demo = pack.demo_activity;
  return h("div", { class: "stack" }, h("div", { class: "row" },
    chip(published ? "منتشرشده" : "پیش‌نویس", published ? "ok" : ""), edit, publish),
    needsRights && h("small", { class: "muted" }, "برای انتشار، حقوق انتشار را در ویرایش بسته ثبت کنید."),
    needsReview && h("small", { class: "muted" }, "انتشار پس از تأیید بازبین ممکن است."),
    demo && (pack.price_rial !== null || demo.count > 0) && h("details", {},
      h("summary", {}, "فعال‌سازی‌های آزمایشی بسته"),
      h("p", {}, `${fa(demo.count)} فعال‌سازی تازه · جمع قیمت آزمایشی ${fa(demo.subtotal_rial.toLocaleString("fa-IR"))} ریال`)),
    demo?.count > 0 && revenuePreview(`${path}/demo-instructor-share`, {
      title: "برآورد آزمایشی سهم مدرس", recipientLabel: "سهم آزمایشی مدرس", recipientField: "instructor_rial",
    }),
    !published && assignmentPanel(path, () => load(page)),
    pack.edition > 0 && editionHistory(path, Boolean(demo)));
}

function editionFeedback(path) {
  const summary = h("summary", {}, "خلاصهٔ بازخورد ناشناس");
  const status = h("p", { class: "muted", role: "status" });
  const panel = h("details", {}, summary, status);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    status.textContent = "";
    if (!panel.open) return;
    busy(summary, async () => {
      const result = await api("GET", path);
      if (panel.isConnected && panel.open && request === latest) {
        status.textContent = FEEDBACK_BANDS[result.band] ?? "";
      }
    });
  });
  return panel;
}

function editionHistory(path, feedbackAvailable) {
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
    list.replaceChildren(h("ul", { class: "docs" }, items.map((item) => h("li",
      { class: feedbackAvailable && !item.price_rial && "wide" },
      h("span", {}, `نسخهٔ ${fa(item.number)}`), h("time", { datetime: item.published_at }, faDate(item.published_at)),
      h("small", {}, RIGHTS[item.rights_basis ?? ""]),
      item.price_rial && h("small", {}, offerTerms(item)), reviewDate(item.reviewed_at), objectiveList(item.objectives),
      feedbackAvailable && !item.price_rial && editionFeedback(`${path}/editions/${item.number}/feedback`)))),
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
