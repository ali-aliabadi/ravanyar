import { field, h } from "./lib.js";

const AUDIENCES = {
  adult: "تمرین بزرگسالان", family: "کودک همراه بزرگسال", group: "گروه همراه بزرگسال",
};
const TOPICS = {
  emotions: "احساس‌ها", memory: "توجه و یادآوری", cooperation: "همکاری", story: "داستان‌گویی",
};
const ACTIVITIES = [
  ["emotions/family", "داستان احساس‌ها همراه کودک", "emotions", ["family"], "دربارهٔ احساس‌های احتمالی یک شخصیت در دو بخش گفت‌وگو کنید."],
  ["emotions/adult", "داستان احساس‌ها برای بزرگسالان", "emotions", ["adult"], "یک مشاهده، یک حدس و یک درخواست روشن را از هم جدا کنید."],
  ["memory/short", "یادآوری سه کارت", "memory", ["family"], "کارت‌ها را ببینید، پنهان کنید و با هم مقایسه کنید."],
  ["memory/long", "یادآوری پنج کارت", "memory", ["adult"], "کلمه‌ها را مرور کنید و روش به‌یادآوردنشان را بررسی کنید."],
  ["teamwork", "تمرین همکاری", "cooperation", ["family", "group"], "گام‌های حل یک مسئلهٔ گروهی را به ترتیب بچینید."],
  ["family-story", "داستان دونفره", "story", ["family"], "به نوبت مسیر یک داستان مشترک را انتخاب کنید."],
];

export function renderPlayActivities(view) {
  const options = (values) => Object.entries(values).map(([value, label]) => h("option", { value }, label));
  const audience = h("select", {}, h("option", { value: "" }, "همهٔ شیوه‌های بازی"), options(AUDIENCES));
  const topic = h("select", {}, h("option", { value: "" }, "همهٔ موضوع‌ها"), options(TOPICS));
  const results = h("div", { class: "directory-grid", "aria-live": "polite" });
  function filter() {
    const matches = ACTIVITIES.filter(([, , theme, modes]) =>
      (!audience.value || modes.includes(audience.value)) && (!topic.value || theme === topic.value));
    results.replaceChildren(...(matches.length ? matches.map(([route, title, theme, modes, description]) =>
      h("article", { class: "card stack" }, h("h2", {}, title),
        h("small", { class: "muted" }, [TOPICS[theme], ...modes.map((mode) => AUDIENCES[mode])].join(" · ")),
        h("p", {}, description), h("a", { class: "btn ghost small", href: `#guide/${route}` }, "شروع تمرین")))
      : [h("p", {}, "برای این ترکیب تمرینی وجود ندارد.")]));
  }
  audience.addEventListener("change", filter);
  topic.addEventListener("change", filter);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بازی و یادگیری"),
    h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما")),
  h("div", { class: "card explore-filters" }, field("شیوهٔ بازی", audience), field("موضوع تمرین", topic)), results);
  filter();
}
