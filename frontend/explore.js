import { api, busy, field, h, toast } from "./lib.js";
import { ARTS_HASH, renderArts } from "./arts.js";
import { SHOW_POST_MVP } from "./mvp.js";
import { listingPanel } from "./catalog-listing.js";

const TOPICS = { stress: "استرس", sleep: "خواب", wellbeing: "سلامت روان" };
const FORMATS = { article: "مقاله", guide: "راهنما", audio: "صوت", podcast: "پادکست", video: "ویدئو", book: "کتاب" };
const LISTENING_LABELS = ["گوش دادم", "لغو ثبت شنیدن"];
const PROGRESS_LABELS = {
  audio: LISTENING_LABELS,
  podcast: LISTENING_LABELS,
  video: ["تماشا کردم", "لغو ثبت تماشا"],
};
const AUDIENCES = { general: "عمومی", caregivers: "والدین و مراقبان", professional: "متخصصان" };
const LEVELS = { introductory: "مقدماتی", in_depth: "عمیق" };
const SOURCE_DATE = new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeZone: "UTC" });
const REVIEW_DATE = new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeZone: "Asia/Tehran" });
const PREFERENCES = "/me/explore-preferences";
const PROGRESS = "/me/explore-progress";
const DISMISSALS = "/me/explore-dismissals";
const QUESTIONS = [
  {
    source: "stress-questions",
    question: "استرس در موقعیت‌های دشوار یعنی چه؟",
    answer: "استرس واکنشی رایج به موقعیت‌های دشوار است و افراد آن را به شکل‌های متفاوتی تجربه می‌کنند. اگر کنار آمدن با آن سخت شده یا کارهای روزمره‌تان را مختل می‌کند، صحبت با یک متخصص می‌تواند کمک کند.",
  },
  {
    source: "sleep-guide",
    question: "برای منظم‌تر شدن خواب از کجا شروع کنم؟",
    answer: "یک ساعت نسبتاً ثابت برای بیدار شدن انتخاب کنید و پیش از خواب زمانی را به آرام شدن اختصاص دهید. اگر مشکل خواب ادامه دارد یا روی زندگی روزمره اثر می‌گذارد، می‌توانید با پزشک مشورت کنید.",
  },
  {
    source: "mental-health",
    question: "سلامت روان چه ارتباطی با زندگی روزمره دارد؟",
    answer: "سلامت روان بر کنار آمدن با فشارها، یادگیری، کار و ارتباط با دیگران اثر می‌گذارد. شرایط زندگی و پشتیبانی خانواده یا جامعه هم می‌توانند بر آن تأثیر بگذارند.",
  },
];

export const resourceLabels = (item) => [TOPICS[item.topic], item.language, FORMATS[item.format],
  AUDIENCES[item.audience], LEVELS[item.difficulty]].filter(Boolean).join("، ");

export function resourceLink(resource, label) {
  return h("a", { class: "btn ghost small", href: resource.url, target: "_blank",
    rel: "noopener noreferrer", "aria-label": `باز کردن منبع ${resource.title}` }, label);
}

export function authorCredit(resource) {
  if (!resource.original_author) return null;
  const name = h("bdi", { dir: "auto" }, resource.original_author);
  return h("small", { class: "muted" }, "پدیدآورندهٔ محتوای اصلی ", resource.author_credit_url
    ? h("a", { href: resource.author_credit_url, target: "_blank", rel: "noopener noreferrer" }, name)
    : name);
}

export function resourceProvenance(resource) {
  return [authorCredit(resource),
    resource.source_date && h("small", { class: "muted" },
      resource.date_kind === "reviewed" ? "بازبینی ناشر در " : "انتشار در ",
      h("time", { datetime: resource.source_date }, SOURCE_DATE.format(new Date(resource.source_date)))),
    h("small", { class: "muted" }, resource.editorial_reviewed_at
      ? ["بازبینی فهرست روان‌یار در ",
        h("time", { datetime: resource.editorial_reviewed_at }, REVIEW_DATE.format(new Date(resource.editorial_reviewed_at)))]
      : "برای این نسخه هنوز بازبینی روان‌یار ثبت نشده است.")];
}

export function sourceCitation(resource) {
  return resource && h("div", { class: "stack" },
    h("div", { class: "row" }, h("strong", {}, "منبع آموزشی"),
      h("small", {}, resource.publisher), resourceLink(resource, resource.title)),
    authorCredit(resource));
}

function questionEntries(catalog, topic = "") {
  return QUESTIONS.flatMap(({ source, question, answer }) => {
    const resource = catalog.find((item) => item.id === source);
    if (!resource || (topic && resource.topic !== topic)) return [];
    return [h("details", {}, h("summary", {}, question), h("div", { class: "stack" },
      h("p", {}, answer), h("div", {}, resourceLink(resource, resource.publisher))))];
  });
}

function learningQuestions(catalog) {
  const entries = questionEntries(catalog);
  return entries.length && h("details", { class: "card" }, h("summary", {}, "پرسش‌های آموزشی"),
    h("div", { class: "stack" }, entries,
      h("div", {}, h("a", { class: "link", href: "#find" }, "یافتن درمانگر"))));
}

async function renderEducationalQuestions(view) {
  const questions = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("section", { class: "card stack" }, h("p", { role: "status" }, "در حال بارگذاری…"));
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "پرسش‌های آموزشی"),
    h("p", {}, "پرسش‌های رایج را همراه با منبعشان بخوانید."),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: "#explore" }, "منابع آموزشی"),
      h("a", { class: "btn ghost small", href: "#find" }, "یافتن درمانگر"))), panel);
  const catalog = await api("GET", "/resources");
  if (!panel.isConnected) return;
  const available = new Set(catalog.filter((resource) => QUESTIONS.some(({ source }) => source === resource.id))
    .map((resource) => resource.topic));
  const topic = h("select", {}, h("option", { value: "" }, "همهٔ موضوع‌ها"),
    Object.entries(TOPICS).filter(([id]) => available.has(id)).map(([value, label]) => h("option", { value }, label)));
  const showQuestions = () => {
    const entries = questionEntries(catalog, topic.value);
    questions.replaceChildren(...(entries.length ? entries : [h("p", { class: "muted" }, "فعلاً پرسش دارای منبع در دسترس نیست.")]));
  };
  topic.addEventListener("change", showQuestions);
  panel.replaceChildren(available.size > 1 && field("موضوع", topic), questions);
  showQuestions();
}

async function renderAssignedResources(view) {
  const list = h("section", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "منابع تعیین‌شده توسط درمانگر"),
    h("a", { class: "btn ghost small", href: "#explore" }, "بازگشت به اکسپلور")),
    h("p", { class: "muted" }, "درمانگر همان جلسه وضعیت انجام تمرین را می‌بیند."), list);
  const load = listingPanel(list, "/me/exercises/resources", ({ id, resource, complete }, page) => {
    const control = h("button", { type: "button", class: "btn ghost small", onclick: () => busy(control, async () => {
      await api("PUT", `/me/exercises/${encodeURIComponent(id)}`, { complete: !complete });
      if (control.isConnected) await load(page);
    }) }, complete ? "برداشتن علامت انجام‌شده" : "ثبت به‌عنوان انجام‌شده");
    return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, resource.title),
      h("small", { class: "muted" }, `${resource.publisher}، ${resourceLabels(resource)}`),
      ...resourceProvenance(resource),
      h("div", { class: "row" }, resourceLink(resource, "باز کردن منبع"), control));
  }, "هنوز منبعی در تمرین‌های شما ثبت نشده است.");
  await load(1);
}

async function renderExplore(view) {
  if (location.hash === ARTS_HASH || location.hash.startsWith(`${ARTS_HASH}/`)) {
    return renderArts(view, location.hash.slice(ARTS_HASH.length + 1));
  }
  if (location.hash === "#explore/assigned") return renderAssignedResources(view);
  if (location.hash === "#explore/questions") return renderEducationalQuestions(view);
  const topic = h("select", {}, h("option", { value: "all" }, "همهٔ موضوع‌ها"),
    Object.entries(TOPICS).map(([value, label]) => h("option", { value }, label)));
  const format = h("select", {}, h("option", { value: "all" }, "همهٔ قالب‌ها"),
    Object.entries(FORMATS).map(([value, label]) => h("option", { value }, label)));
  const audience = h("select", {}, h("option", { value: "all" }, "همهٔ مخاطبان"),
    Object.entries(AUDIENCES).map(([value, label]) => h("option", { value }, label)));
  const difficulty = h("select", {}, h("option", { value: "all" }, "همهٔ سطح‌ها"),
    Object.entries(LEVELS).map(([value, label]) => h("option", { value }, label)));
  const language = h("select", { disabled: true }, h("option", { value: "" }, "همهٔ زبان‌ها"));
  const completion = h("select", { disabled: true }, h("option", { value: "all" }, "همهٔ وضعیت‌ها"),
    h("option", { value: "completed" }, "تکمیل‌شده"),
    h("option", { value: "unfinished" }, "تکمیل‌نشده"));
  const recommended = h("option", { value: "recommended" }, "موضوع‌های انتخابی شما");
  const resources = h("section", { class: "directory-grid", "aria-label": "منابع آموزشی", "aria-live": "polite" });
  const choices = Object.entries(TOPICS).map(([value, label]) => {
    const checkbox = h("input", { type: "checkbox", value });
    return { checkbox, label: h("label", {}, checkbox, label) };
  });
  const reviewed = h("input", { type: "checkbox" });
  const inputs = h("fieldset", { class: "stack explore-topics", disabled: true },
    h("legend", {}, "موضوع‌های پیشنهادی"),
    h("div", { class: "checks" }, choices.map((choice) => choice.label)),
    h("div", { class: "checks" }, h("label", {}, reviewed, "فقط منابع بازبینی‌شدهٔ روان‌یار در پیشنهادها")));
  const save = h("button", { class: "btn primary small", type: "submit", disabled: true }, "ذخیرهٔ موضوع‌ها");
  const clear = h("button", { class: "btn ghost small", type: "button", hidden: true }, "خاموش کردن پیشنهادها");
  const form = h("form", { class: "stack" }, inputs, h("div", { class: "row" }, save, clear));
  const preferenceSummary = h("summary", {}, "تنظیم پیشنهادها");
  const hiddenList = h("ul", { class: "docs", "aria-label": "منابع پنهان‌شده از پیشنهادها", hidden: true });
  const preferences = h("details", { class: "card" }, preferenceSummary, form, hiddenList);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "منابع آموزشی"),
    SHOW_POST_MVP && h("a", { href: ARTS_HASH, class: "btn ghost small" }, "هنر و روان‌شناسی"),
    h("a", { href: "#explore/assigned", class: "btn ghost small" }, "منابع تعیین‌شده توسط درمانگر")),
    preferences, h("div", { class: "card explore-filters" }, field("موضوع", topic), field("قالب", format),
      field("مخاطب", audience), field("سطح مطالعه", difficulty), field("زبان منبع", language),
      field("وضعیت مطالعه", completion)), resources);
  const [catalog, settings, reading, dismissed] = await Promise.all([
    api("GET", "/resources"), api("GET", PREFERENCES), api("GET", PROGRESS).catch(() => null),
    api("GET", DISMISSALS),
  ]);
  if (!resources.isConnected) return;
  const languages = [...new Set(catalog.map((resource) => resource.language).filter(Boolean))];
  language.append(...languages.sort((a, b) => a.localeCompare(b, "fa"))
    .map((value) => h("option", { value }, value)));
  language.disabled = languages.length < 2;
  completion.disabled = !reading;
  const questions = learningQuestions(catalog);
  if (questions) preferences.before(questions);
  inputs.disabled = save.disabled = false;
  let saved = new Set(settings.topics);
  let reviewedOnly = Boolean(settings.reviewed_only);
  const hidden = new Set(dismissed);
  const progress = new Map(Object.entries(reading?.items ?? {}));
  const updating = new Set();
  let changingDismissal = false;

  function dismissalButton(resource, dismiss) {
    return h("button", { type: "button", class: "btn ghost small",
      onclick: (event) => busy(event.currentTarget, async () => {
        if (changingDismissal || inputs.disabled) return;
        changingDismissal = save.disabled = clear.disabled = true;
        try {
          await api("PUT", DISMISSALS, { resource: resource.id, dismissed: dismiss });
          if (dismiss) hidden.add(resource.id);
          else hidden.delete(resource.id);
          if (!resources.isConnected) return;
          renderHidden();
          filter();
          (dismiss ? topic : (hiddenList.querySelector("button") ?? preferenceSummary)).focus();
        } finally {
          changingDismissal = save.disabled = clear.disabled = false;
        }
      }),
    }, dismiss ? "پنهان کردن از پیشنهادها" : "بازگرداندن به پیشنهادها");
  }

  function renderHidden() {
    const items = catalog.filter((resource) => hidden.has(resource.id));
    hiddenList.hidden = items.length === 0;
    hiddenList.replaceChildren(...items.map((resource) => h("li", {},
      h("span", {}, resource.title), dismissalButton(resource, false))));
  }

  function progressControls(resource) {
    const completed = progress.has(resource.id);
    const labels = PROGRESS_LABELS[resource.format] ?? ["مطالعه کردم", "لغو ثبت مطالعه"];
    const toggle = h("button", { class: "btn ghost small", type: "button", "data-control": "read",
      disabled: updating.has(resource.id), "aria-pressed": String(completed) },
    labels[completed ? 1 : 0]);
    const feedback = h("select", { "data-control": "feedback", disabled: updating.has(resource.id) },
      h("option", { value: "" }, "بدون بازخورد"),
      h("option", { value: "helpful" }, "مفید بود"),
      h("option", { value: "not_helpful" }, "مفید نبود"));
    feedback.value = progress.get(resource.id) ?? "";
    async function update(control, complete, value) {
      if (updating.has(resource.id)) return;
      updating.add(resource.id);
      try {
        await api("PUT", `${PROGRESS}/${encodeURIComponent(resource.id)}`, { complete, feedback: value });
        if (complete) progress.set(resource.id, value);
        else progress.delete(resource.id);
      } finally {
        updating.delete(resource.id);
        if (resources.isConnected) {
          filter();
          const updated = resources.querySelector(`[data-resource="${CSS.escape(resource.id)}"] [data-control="${control}"]`);
          (updated ?? completion).focus();
        }
      }
    }
    toggle.addEventListener("click", () => busy(toggle, () => update("read", !completed, null)));
    feedback.addEventListener("change", () => busy(feedback, () => update("feedback", true, feedback.value || null)));
    return h("div", { class: "stack" }, h("div", {}, toggle),
      completed && field("بازخورد خصوصی", feedback));
  }

  function filter() {
    const matching = catalog.filter((resource) => {
      if (format.value !== "all" && format.value !== resource.format) return false;
      if (audience.value !== "all" && audience.value !== resource.audience) return false;
      if (difficulty.value !== "all" && difficulty.value !== resource.difficulty) return false;
      if (language.value && language.value !== resource.language) return false;
      if (completion.value !== "all" && (completion.value === "completed") !== progress.has(resource.id)) {
        return false;
      }
      if (topic.value === "recommended") {
        return saved.has(resource.topic) && !hidden.has(resource.id) && (!reviewedOnly || resource.editorial_reviewed_at);
      }
      return topic.value === "all" || resource.topic === topic.value;
    });
    if (!matching.length) {
      resources.replaceChildren(h("p", { class: "muted" }, "منبعی با فیلترهای انتخابی پیدا نشد."));
      return;
    }
    resources.replaceChildren(...matching.map((resource) => h("article", { class: "card stack", "data-resource": resource.id },
      h("div", {}, h("h2", {}, resource.title),
        h("small", { class: "muted" }, [resource.publisher, resourceLabels(resource)].filter(Boolean).join("، "))),
      ...resourceProvenance(resource),
      h("p", { class: "muted" }, resource.description),
      h("div", { class: "row" }, resourceLink(resource, "باز کردن منبع"),
        topic.value === "recommended" && dismissalButton(resource, true)),
      reading && progressControls(resource))));
  }

  function applyPreferences() {
    for (const { checkbox } of choices) checkbox.checked = saved.has(checkbox.value);
    reviewed.checked = reviewedOnly;
    clear.hidden = !saved.size;
    if (saved.size) {
      topic.prepend(recommended);
      topic.value = recommended.value;
    } else {
      recommended.remove();
      if (!topic.value) topic.value = "all";
    }
    filter();
  }

  async function persist(topics, selectedReview) {
    inputs.disabled = save.disabled = clear.disabled = true;
    try {
      const reviewed_only = Boolean(topics.length && selectedReview);
      await api("PUT", PREFERENCES, { topics, reviewed_only });
      if (!form.isConnected) return;
      saved = new Set(topics);
      reviewedOnly = reviewed_only;
      if (!saved.size) hidden.clear();
      renderHidden();
      applyPreferences();
      toast(topics.length ? "موضوع‌ها ذخیره شدند." : "پیشنهادها خاموش شدند.", true);
    } finally {
      inputs.disabled = save.disabled = clear.disabled = false;
    }
  }

  for (const select of [topic, format, audience, difficulty, language, completion]) {
    select.addEventListener("change", filter);
  }
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(save, () => persist(choices.filter(({ checkbox }) => checkbox.checked).map(({ checkbox }) => checkbox.value), reviewed.checked));
  });
  clear.addEventListener("click", () => busy(clear, () => persist([], false)));
  renderHidden();
  applyPreferences();
}

export const exploreTab = { id: "explore", label: "اکسپلور", render: renderExplore };
