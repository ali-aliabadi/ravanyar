import { chip, field, h } from "./lib.js";

export const ARTS_HASH = "#explore/arts";
export const ARTS_TOPICS = Object.freeze({
  relationships: "روابط", grief: "سوگ", emotion: "هیجان", setbacks: "رویارویی با ناکامی",
  identity: "هویت",
});

export function artsTopicLink(topic) {
  return Object.hasOwn(ARTS_TOPICS, topic) && h("a", {
    class: "btn ghost small", href: `${ARTS_HASH}/${topic}`,
  }, `هنر و روان‌شناسی · ${ARTS_TOPICS[topic]}`);
}
const WORKS = [
  {
    title: "هدیهٔ مغان", creator: "او. هنری", theme: "relationships", format: "داستان کوتاه",
    reading: "جیم و دلا هر کدام می‌خواهند محبتشان را با هدیه‌ای نشان دهند، بی‌آنکه از تصمیم طرف مقابل خبر داشته باشند. داستان فرصتی می‌دهد فکر کنیم بیان خواسته‌ها و شنیدن خواستهٔ طرف مقابل چه تفاوتی در یک رابطه ایجاد می‌کند.",
    source: "پروژهٔ گوتنبرگ", url: "https://www.gutenberg.org/ebooks/7256",
  },
  {
    title: "اهمیت ارنست بودن", creator: "اسکار وایلد، ۱۸۹۵", theme: "relationships", format: "نمایشنامه",
    reading: "جک در لندن خودش را ارنست معرفی می‌کند و در روستا با نام جک شناخته می‌شود. در پردهٔ اول، نوشته‌ای روی جعبهٔ سیگار باعث می‌شود این دو نام در یک گفت‌وگو به هم برسند. ببینید الجرنون چگونه از یک نشانهٔ کوچک به برداشت تازه‌ای دربارهٔ دوستش می‌رسد.",
    prompts: [
      "پیش از دیدن نوشته، الجرنون دربارهٔ دوستش چه می‌دانست و چه چیز را فقط فرض کرده بود؟",
      "جک در لندن و روستا از هر نام چه استفاده‌ای می‌کند؟ پاسخ او به پرسش الجرنون چه چیزی روشن می‌کند؟",
    ],
    source: "پروژهٔ گوتنبرگ (متن انگلیسی)", url: "https://www.gutenberg.org/ebooks/844",
  },
  {
    title: "مهمانی باغ", creator: "کاترین منسفیلد", theme: "grief", format: "داستان کوتاه",
    reading: "خبر مرگ همسایه، لورا را میان شور مهمانی و اندوه خانواده‌ای نزدیک قرار می‌دهد. به واکنش کسانی توجه کنید که خبر یکسانی شنیده‌اند، ولی از جایگاه‌های متفاوتی به آن نگاه می‌کنند.",
    source: "پروژهٔ گوتنبرگ", url: "https://www.gutenberg.org/ebooks/1429",
  },
  {
    title: "کامیناندس ۳: لامیگوس", creator: "بلندر استودیو، ۲۰۱۶", theme: "relationships", format: "مجموعهٔ انیمیشن",
    reading: "در زمستان پاتاگونیا، کورو و اوتی هر دو می‌خواهند به یک میوه برسند. فیلم این رقابت را با حرکت و مکث نشان می‌دهد. هنگام تماشا ببینید کدام رفتار به شما کمک می‌کند خواستهٔ هر شخصیت را حدس بزنید.",
    prompts: [
      "کدام حرکت کورو یا اوتی نشان می‌دهد که متوجه خواستهٔ طرف مقابل شده است؟",
      "اگر یکی از شخصیت‌ها می‌توانست حرف بزند، در لحظهٔ رقابت چه درخواستی می‌توانست مطرح کند؟",
    ],
    source: "بلندر استودیو", url: "https://studio.blender.org/projects/caminandes-3/",
  },
  {
    title: "شب پرستاره", creator: "ونسان ون‌گوگ", theme: "emotion", format: "نقاشی",
    reading: "خطوط چرخان آسمان در کنار شکل‌های ساکن روستا قرار گرفته‌اند. برای یک بیننده این تضاد می‌تواند آرام‌بخش باشد و برای دیگری حس حرکت یا ناآرامی ایجاد کند. نگاه کنید کدام بخش تصویر نخست توجه شما را جلب می‌کند.",
    source: "موزهٔ هنر مدرن نیویورک", url: "https://www.moma.org/collection/works/79802",
  },
  {
    title: "خودنگارهٔ ون‌گوگ", creator: "ونسان ون‌گوگ، ۱۸۸۷", theme: "identity", format: "نقاشی",
    reading: "ون‌گوگ در این خودنگاره با کلاهی خاکستری و لباسی به سبک پاریس دیده می‌شود. به انتخاب رنگ، لباس و زاویهٔ نگاه توجه کنید. این جزئیات به ما سرنخ می‌دهند که هنرمند چگونه خودش را در این تصویر معرفی کرده است.",
    prompts: [
      "کدام جزئیات در نخستین برداشت شما از این پرتره اثر دارند؟",
      "اگر هنرمند همین حالت را با لباسی دیگر و رنگ‌های متفاوت نقاشی می‌کرد، برداشت شما چه تغییری می‌کرد؟",
    ],
    source: "رایکس‌موزیوم", url: "https://www.rijksmuseum.nl/en/collection/object/Self-portrait--72f97ac66c33f86b161cd51d62f7d365",
  },
  {
    title: "گفت‌وگو دربارهٔ خودنگارهٔ ون‌گوگ", creator: "رایکس‌موزیوم، هلندی، ۳۷ دقیقه", theme: "identity", format: "پادکست",
    reading: "این گفت‌وگوی موزه به خودنگارهٔ پاریس و تجربه‌های ون‌گوگ با رنگ و شیوهٔ نقاشی می‌پردازد. می‌توانید هنگام شنیدن، تصویر خودنگاره را کنار توضیح‌های موزه ببینید.",
    prompts: [
      "پیش از شنیدن، یک جزئیات از تصویر را یادداشت کنید. در گفت‌وگو چه نکته‌ای دربارهٔ آن پیدا کردید؟",
      "اگر می‌خواستید خودتان را در تصویری معرفی کنید، چه جزئیاتی را انتخاب می‌کردید؟",
    ],
    source: "رایکس‌موزیوم", sourceAction: "شنیدن در",
    url: "https://www.rijksmuseum.nl/en/story/zelfportret-van-vincent-van-gogh",
  },
  {
    title: "یک هفته", creator: "باستر کیتون و ادی کلاین، ۱۹۲۰", theme: "setbacks", format: "فیلم کوتاه",
    reading: "یک زوج جوان می‌خواهند با قطعه‌های آماده خانه بسازند، اما نتیجه با نقشهٔ اولیه فرق دارد. فیلم از راه کمدی نشان می‌دهد هر تلاش چه فرصت تازه‌ای می‌سازد و چه زمانی تغییر نقشه به ادامهٔ کار کمک می‌کند.",
    prompts: [
      "در کدام صحنه یکی از شخصیت‌ها پس از یک مانع روشش را تغییر می‌دهد؟ چه حرکتی این تغییر را نشان می‌دهد؟",
      "اگر این دو پیش از ادامهٔ کار مکث می‌کردند، چه گزینه‌های دیگری پیش رویشان بود؟",
    ],
    source: "دورهٔ آزاد ام‌آی‌تی",
    url: "https://ocw.mit.edu/courses/21l-011-the-film-experience-fall-2013/pages/films-readings/public-domain-films/",
  },
  {
    title: "سمفونی ششم، پاستورال", creator: "لودویگ فان بتهوون", theme: "emotion", format: "موسیقی",
    reading: "بتهوون برای بخش اول سمفونی از احساس ورود به روستا الهام گرفته است. هنگام شنیدن، ببینید تکرار ملودی و تغییر شدت صدا چه تأثیری بر برداشت شما از حال‌وهوای قطعه دارند.",
    prompts: ["وقتی ملودی آغازین دوباره شنیده می‌شود، حس شما چه تغییری می‌کند؟"],
    source: "موزوپن",
    url: "https://musopen.org/music/2568-symphony-no-6-in-f-major-pastoral-op-68/",
  },
];

export function renderArts(view, theme) {
  const choice = h("select", {}, h("option", { value: "" }, "همهٔ موضوع‌ها"),
    Object.entries(ARTS_TOPICS).map(([value, label]) => h("option", { value }, label)));
  if (Object.hasOwn(ARTS_TOPICS, theme)) choice.value = theme;
  const formats = [...new Set(WORKS.map((work) => work.format))];
  const format = h("select", {}, h("option", { value: "" }, "همهٔ نوع‌ها"),
    formats.map((value) => h("option", { value }, value)));
  const collection = h("section", { class: "directory-grid", "aria-live": "polite" });
  const related = h("a", { class: "btn ghost small" });
  function filter() {
    related.hidden = !choice.value;
    related.href = `#marketplace/learning-packs/topics/${choice.value}`;
    related.textContent = choice.value ? `بسته‌های آموزشی · ${ARTS_TOPICS[choice.value]}` : "";
    const selected = WORKS.filter((work) => (!choice.value || work.theme === choice.value)
      && (!format.value || work.format === format.value));
    if (!selected.length) {
      collection.replaceChildren(h("p", { class: "muted" }, "اثری با این موضوع و نوع پیدا نشد."));
      return;
    }
    collection.replaceChildren(...selected.map((work) => h("article", { class: "card stack" },
      h("div", {}, h("h2", {}, work.title), h("small", { class: "muted" }, `${work.creator}، ${work.format}`)),
      h("div", {}, chip(ARTS_TOPICS[work.theme])), h("p", {}, work.reading),
      work.prompts && h("details", {}, h("summary", {}, "پرسش‌های گفت‌وگو"),
        h("ul", {}, work.prompts.map((prompt) => h("li", {}, prompt)))),
      h("div", {}, h("a", { class: "btn ghost small", href: work.url, target: "_blank",
        rel: "noopener noreferrer" }, `${work.sourceAction ?? "دیدن اثر در"} ${work.source}`)))));
  }
  choice.addEventListener("change", () => {
    history.replaceState(history.state, "", choice.value ? `${ARTS_HASH}/${choice.value}` : ARTS_HASH);
    filter();
  });
  format.addEventListener("change", filter);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "هنر و روان‌شناسی"),
    h("a", { href: "#explore", class: "btn ghost small" }, "بازگشت به اکسپلور")),
    h("div", { class: "card row" }, field("موضوع", choice), field("نوع اثر", format), related), collection);
  filter();
}
