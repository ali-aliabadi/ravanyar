import { api, field, h } from "./lib.js";

const TOPICS = { all: "همهٔ موضوع‌ها", stress: "استرس", sleep: "خواب", wellbeing: "سلامت روان" };

export function resourceLink(resource, label) {
  return h("a", { class: "btn ghost small", href: resource.url, target: "_blank",
    rel: "noopener noreferrer", "aria-label": `باز کردن منبع ${resource.title}` }, label);
}

async function renderExplore(view) {
  const topic = h("select", {}, Object.entries(TOPICS).map(([value, label]) => h("option", { value }, label)));
  const resources = h("section", { class: "directory-grid", "aria-label": "منابع آموزشی", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "منابع آموزشی")),
    h("div", { class: "card" }, field("موضوع", topic)), resources);
  const catalog = await api("GET", "/resources");
  function filter() {
    const matching = catalog.filter((resource) => topic.value === "all" || resource.topic === topic.value);
    resources.replaceChildren(...matching.map((resource) => h("article", { class: "card stack" },
      h("div", {}, h("h2", {}, resource.title),
        h("small", { class: "muted" }, `${resource.publisher}، ${resource.language}`)),
      h("p", { class: "muted" }, resource.description),
      h("div", {}, resourceLink(resource, "باز کردن منبع")))));
  }
  topic.addEventListener("change", filter);
  filter();
}

export const exploreTab = { id: "explore", label: "اکسپلور", render: renderExplore };
