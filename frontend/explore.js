import { api, busy, field, h, toast } from "./lib.js";

const TOPICS = { stress: "استرس", sleep: "خواب", wellbeing: "سلامت روان" };
const PREFERENCES = "/me/explore-preferences";

export function resourceLink(resource, label) {
  return h("a", { class: "btn ghost small", href: resource.url, target: "_blank",
    rel: "noopener noreferrer", "aria-label": `باز کردن منبع ${resource.title}` }, label);
}

async function renderExplore(view) {
  const topic = h("select", {}, h("option", { value: "all" }, "همهٔ موضوع‌ها"),
    Object.entries(TOPICS).map(([value, label]) => h("option", { value }, label)));
  const recommended = h("option", { value: "recommended" }, "موضوع‌های انتخابی شما");
  const resources = h("section", { class: "directory-grid", "aria-label": "منابع آموزشی", "aria-live": "polite" });
  const choices = Object.entries(TOPICS).map(([value, label]) => {
    const checkbox = h("input", { type: "checkbox", value });
    return { checkbox, label: h("label", {}, checkbox, label) };
  });
  const inputs = h("fieldset", { class: "stack explore-topics", disabled: true },
    h("legend", {}, "موضوع‌های پیشنهادی"),
    h("div", { class: "checks" }, choices.map((choice) => choice.label)));
  const save = h("button", { class: "btn primary small", type: "submit", disabled: true }, "ذخیرهٔ موضوع‌ها");
  const clear = h("button", { class: "btn ghost small", type: "button", hidden: true }, "خاموش کردن پیشنهادها");
  const form = h("form", { class: "stack" }, inputs, h("div", { class: "row" }, save, clear));
  const preferences = h("details", { class: "card" }, h("summary", {}, "تنظیم پیشنهادها"), form);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "منابع آموزشی")),
    preferences, h("div", { class: "card" }, field("موضوع", topic)), resources);
  const [catalog, settings] = await Promise.all([api("GET", "/resources"), api("GET", PREFERENCES)]);
  if (!resources.isConnected) return;
  inputs.disabled = save.disabled = false;
  let saved = new Set(settings.topics);

  function filter() {
    const matching = catalog.filter((resource) => {
      if (topic.value === "recommended") return saved.has(resource.topic);
      return topic.value === "all" || resource.topic === topic.value;
    });
    resources.replaceChildren(...matching.map((resource) => h("article", { class: "card stack" },
      h("div", {}, h("h2", {}, resource.title),
        h("small", { class: "muted" }, `${resource.publisher}، ${resource.language}`)),
      h("p", { class: "muted" }, resource.description),
      h("div", {}, resourceLink(resource, "باز کردن منبع")))));
  }

  function applyPreferences() {
    for (const { checkbox } of choices) checkbox.checked = saved.has(checkbox.value);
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

  async function persist(topics) {
    inputs.disabled = save.disabled = clear.disabled = true;
    try {
      await api("PUT", PREFERENCES, { topics });
      if (!form.isConnected) return;
      saved = new Set(topics);
      applyPreferences();
      toast(topics.length ? "موضوع‌ها ذخیره شدند." : "پیشنهادها خاموش شدند.", true);
    } finally {
      inputs.disabled = save.disabled = clear.disabled = false;
    }
  }

  topic.addEventListener("change", filter);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(save, () => persist(choices.filter(({ checkbox }) => checkbox.checked).map(({ checkbox }) => checkbox.value)));
  });
  clear.addEventListener("click", () => busy(clear, () => persist([])));
  applyPreferences();
}

export const exploreTab = { id: "explore", label: "اکسپلور", render: renderExplore };
