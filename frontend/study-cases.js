import { showStudyProgress, studyProgressButton } from "./academic-study-progress.js";
import { h } from "./lib.js";

const CASES = [
  {
    id: "new-job",
    title: "شروع یک کار تازه",
    scenario: "فردی پس از تغییر شغل، از کمک گرفتن دربارهٔ کارهای ناآشنا پرهیز می‌کند. او می‌گوید نمی‌خواهد همکاران تازه‌اش تصور کنند برای این کار مناسب نیست. هنوز نمی‌دانیم همکاران چطور به درخواست کمک واکنش نشان می‌دهند.",
    questions: [
      "در این روایت کدام بخش مشاهدهٔ مستقیم و کدام بخش برداشت شخصیت است؟",
      "چه پرسشی به روشن شدن تجربهٔ او از درخواست کمک در این محیط کمک می‌کند؟",
      "چطور می‌توان پرسید او چه تغییری را برای خودش مفید می‌داند؟",
    ],
  },
  {
    id: "student-group",
    title: "بازگشت به جمع دانشجویی",
    scenario: "دانشجویی پس از جابه‌جایی به شهر دیگری در بحث‌های گروهی کمتر شرکت می‌کند. یکی از هم‌گروهی‌ها این رفتار را بی‌علاقگی می‌داند. خود دانشجو می‌گوید هنوز روال تازه‌ای برای رفت‌وآمد و مطالعه پیدا نکرده است.",
    questions: [
      "پیش از نتیجه‌گیری دربارهٔ انگیزه، چه چیزهایی دربارهٔ شرایط روزمره باید روشن‌تر شود؟",
      "اگر فقط حرف هم‌گروهی در دسترس باشد، چه فرضیه‌هایی ممکن است نادیده بماند؟",
      "چگونه می‌توان نقش محیط و انتظارات گروه را در کنار تجربهٔ دانشجو بررسی کرد؟",
    ],
  },
];

export const STUDY_CASE_TITLES = Object.fromEntries(CASES.map(({ id, title }) => [id, title]));

export function studyCaseLink(id) {
  return id && h("a", { class: "btn ghost small", href: `#guide/cases/${encodeURIComponent(id)}` },
    STUDY_CASE_TITLES[id]);
}

export async function renderStudyCases(view, selected, learner) {
  const entries = CASES.map((item) => {
    const questions = h("ol", { class: "steps stack" }, item.questions.map((question) => h("li", {}, question)));
    const body = h("div", { class: "stack" }, h("p", {}, item.scenario), h("h2", {}, "پرسش‌های گفت‌وگو"), questions,
      learner && h("div", {}, studyProgressButton(item.id)));
    return h("details", { class: "card", open: selected === item.id }, h("summary", {}, item.title), body);
  });
  const panel = h("section", { class: "stack", "aria-label": "روایت‌های آموزشی" }, entries);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "مطالعهٔ موردی آموزشی"),
    h("p", {}, "این روایت‌های ساختگی برای گفت‌وگوی آموزشی دربارهٔ موقعیت‌ها و فرضیه‌های مختلف نوشته شده‌اند."),
    h("div", { class: "row" }, h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما"),
      h("a", { class: "btn ghost small", href: "#workshops" }, "کارگاه‌های آموزشی"),
      learner && h("a", { class: "btn ghost small", href: "#workshops/study-cases" }, "گروه‌های مطالعهٔ موردی"),
      h("a", { class: "btn ghost small", href: "#guide/mentors" }, "فهرست راهنمایان آموزشی"))),
  panel);
  if (learner) await showStudyProgress(panel);
}
