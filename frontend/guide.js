import { renderAcademicMentors } from "./academic-mentors.js";
import { renderChildCentreReview } from "./child-centre-review.js";
import { renderChildCentreRecord, renderChildCentreTraining } from "./child-centre-training.js";
import { deviceChecks } from "./device-check.js";
import { renderEmotionsActivity } from "./emotions-activity.js";
import { renderFamilyStory } from "./family-story-activity.js";
import { h } from "./lib.js";
import { renderMemoryActivity } from "./memory-activity.js";
import { renderMentoringRequests } from "./mentoring-requests.js";
import { SHOW_POST_MVP } from "./mvp.js";
import { renderPlayActivities } from "./play-activities.js";
import { renderResearchReadings } from "./research-readings.js";
import { renderStudyCases } from "./study-cases.js";
import { renderTeamworkActivity } from "./teamwork-activity.js";
import { renderTrustedContact } from "./trusted-contact.js";
import { renderWorkplaceGuide } from "./workplace-programs.js";

const GUIDES = {
  client: {
    title: "راهنمای شروع برای مراجعان",
    steps: [
      ["ورود و پذیرش اسناد", "با شمارهٔ همراه و کد ورود وارد شوید. شرایط استفاده و سیاست حریم خصوصی را در بخش حساب مرور کنید.", "account"],
      ["درمانگر خود را پیدا کنید", "تخصص، هزینه و زمان‌های آزاد درمانگران تأییدشده را بررسی کنید.", "find"],
      ["نوبت خود را مدیریت کنید", "پس از رزرو، زمان جلسه و گزینه‌های لغو یا جابه‌جایی را در نوبت‌های من ببینید.", "bookings"],
      ["دوربین و میکروفون را بررسی کنید", "حتی پیش از رزرو می‌توانید دسترسی مرورگر به دستگاه‌ها را بررسی کنید.", "guide/devices"],
      ["آمادهٔ جلسه شوید", "از ۱۰ دقیقه پیش از شروع می‌توانید وارد شوید و پیش از اتصال دسترسی دوربین و میکروفون را بررسی کنید.", "bookings"],
      ["رضایت‌ها را مرور کنید", "در بخش حساب، متن رضایت‌ها و گزینهٔ خلاصهٔ هوشمند جلسه را ببینید.", "account"],
    ],
  },
  therapist: {
    title: "راهنمای شروع برای درمانگران",
    steps: [
      ["پروفایل حرفه‌ای را کامل کنید", "نام نمایشی، عنوان حرفه‌ای، تخصص و هزینهٔ جلسه را وارد کنید.", "profile"],
      ["مدارک را برای بررسی بفرستید", "پروانهٔ خود را بارگذاری کنید، درخواست بررسی را بفرستید و وضعیت آن را در پروفایل ببینید.", "profile"],
      ["زمان‌های آزاد را اعلام کنید", "پس از تأیید پروفایل، زمان آزاد اضافه کنید و از بخش زمان‌های من به نوبت رزروشده بپیوندید.", "slots"],
      ["دوربین و میکروفون را بررسی کنید", "برای آمادگی جلسه اجازهٔ دسترسی مرورگر را بررسی کنید.", "guide/devices"],
      ["خلاصهٔ جلسه را بازبینی کنید", "اگر هر دو طرف خلاصهٔ هوشمند را فعال کرده باشند، پیش‌نویس پیش از نمایش به مراجع نیاز به تأیید شما دارد.", "notes"],
    ],
  },
};

export const INSTALL_GUIDANCE = "در مرورگرهای پشتیبانی‌شده، از منوی مرورگر گزینهٔ نصب یا افزودن به صفحهٔ اصلی را انتخاب کنید. روان‌یار برای ورود و استفاده به اینترنت نیاز دارد.";

export function introduction(role, description = "راهنمای نوشتاری در ادامه آمده است.") {
  const label = role === "client" ? "ویدئوی معرفی برای مراجعان" : "ویدئوی معرفی برای درمانگران";
  const video = h("video", { controls: true, playsinline: true, preload: "none", "aria-label": label });
  const section = h("details", { class: "card intro-video" }, h("summary", {}, label),
    h("p", { class: "muted" }, `۳۶ ثانیه، بدون صدا. ${description}`), video);
  section.addEventListener("toggle", () => {
    if (section.open && !video.hasAttribute("src")) video.src = `/media/${role}-intro.mp4`;
    if (!section.open) video.pause();
  });
  return section;
}

export const guide = {
  id: "guide",
  label: "راهنمای شروع",
  render(view, { me }) {
    const [, section, choice] = location.hash.split("/");
    if (section === "cases") return renderStudyCases(view, choice, me.role === "client");
    if (section === "research") return renderResearchReadings(view, choice, me.role === "client");
    if (location.hash === "#guide/devices") {
      view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "تست دوربین و میکروفون"),
        h("a", { class: "btn ghost small", href: "#guide" }, "بازگشت به راهنما")),
      h("section", { class: "card stack" },
        h("p", {}, "دسترسی هر دستگاه را جداگانه بررسی کنید. صدا و تصویر فقط برای لحظهٔ تست در مرورگر استفاده می‌شوند."),
        deviceChecks()));
      return;
    }
    if (location.hash === "#guide/mentors") return renderAcademicMentors(view, me.role);
    if (location.hash === "#guide/mentoring-requests" || location.hash.startsWith("#guide/mentoring-requests/")) {
      return renderMentoringRequests(view, me.role);
    }
    if (location.hash === "#guide/play") return renderPlayActivities(view);
    if (section === "emotions") return renderEmotionsActivity(view, choice);
    if (location.hash === "#guide/teamwork") return renderTeamworkActivity(view);
    if (section === "memory") return renderMemoryActivity(view, choice);
    if (location.hash === "#guide/family-story") return renderFamilyStory(view);
    if (section === "child-centres") {
      if (choice === "review") return renderChildCentreReview(view);
      return choice === "record" ? renderChildCentreRecord(view) : renderChildCentreTraining(view);
    }
    if (location.hash === "#guide/workplace" && me.role === "client") return renderWorkplaceGuide(view);
    if (location.hash === "#guide/trusted-contact" && me.role === "client") return renderTrustedContact(view);
    const { title, steps } = GUIDES[me.role];
    view.replaceChildren(
      h("div", { class: "hero" }, h("h1", {}, title),
        h("div", { class: "row" },
          SHOW_POST_MVP && h("a", { class: "btn ghost small", href: "#guide/cases" }, "مطالعهٔ موردی آموزشی"),
          SHOW_POST_MVP && h("a", { class: "btn ghost small", href: "#guide/research" }, "مطالعهٔ پژوهش‌ها"),
          SHOW_POST_MVP && h("a", { class: "btn ghost small", href: "#guide/play" }, "بازی و یادگیری"),
          SHOW_POST_MVP && h("a", { class: "btn ghost small", href: "#guide/child-centres" }, "تمرین کارکنان مراکز کودک"),
          me.role === "client" && h("a", { class: "btn ghost small", href: "#explore/questions" }, "پرسش‌های آموزشی"),
          SHOW_POST_MVP && me.role === "client" && h("a", { class: "btn ghost small", href: "#guide/workplace" }, "کد برنامهٔ محل کار"))),
      introduction(me.role),
      h("div", { class: "card" }, h("ol", { class: "steps stack" }, steps.map(([label, detail, tab]) =>
        h("li", {}, h("a", { class: "link", href: `#${tab}` }, label), h("small", { class: "muted" }, detail))))),
      h("section", { class: "card stack" }, h("h2", {}, "نصب روان‌یار"),
        h("p", {}, INSTALL_GUIDANCE)),
    );
  },
};
