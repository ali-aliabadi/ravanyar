import { renderEmotionsActivity } from "./emotions-activity.js";
import { h } from "./lib.js";
import { renderResearchReadings } from "./research-readings.js";
import { renderStudyCases } from "./study-cases.js";

const GUIDES = {
  client: {
    title: "راهنمای شروع برای مراجعان",
    steps: [
      ["درمانگر خود را پیدا کنید", "تخصص، هزینه و زمان‌های آزاد درمانگران تأییدشده را بررسی کنید.", "find"],
      ["نوبت خود را مدیریت کنید", "پس از رزرو، زمان جلسه و گزینه‌های لغو یا جابه‌جایی را در نوبت‌های من ببینید.", "bookings"],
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
      ["خلاصهٔ جلسه را بازبینی کنید", "اگر هر دو طرف خلاصهٔ هوشمند را فعال کرده باشند، پیش‌نویس پیش از نمایش به مراجع نیاز به تأیید شما دارد.", "notes"],
    ],
  },
};

export const guide = {
  id: "guide",
  label: "راهنمای شروع",
  render(view, { me }) {
    if (location.hash === "#guide/cases") return renderStudyCases(view);
    if (location.hash === "#guide/research") return renderResearchReadings(view);
    if (location.hash === "#guide/emotions") return renderEmotionsActivity(view);
    const { title, steps } = GUIDES[me.role];
    view.replaceChildren(
      h("div", { class: "hero" }, h("h1", {}, title),
        h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: "#guide/cases" }, "مطالعهٔ موردی آموزشی"),
          h("a", { class: "btn ghost small", href: "#guide/research" }, "مطالعهٔ پژوهش‌ها"),
          h("a", { class: "btn ghost small", href: "#guide/emotions" }, "داستان احساس‌ها"))),
      h("div", { class: "card" }, h("ol", { class: "steps stack" }, steps.map(([label, detail, tab]) =>
        h("li", {}, h("a", { class: "link", href: `#${tab}` }, label), h("small", { class: "muted" }, detail))))),
      h("section", { class: "card stack" }, h("h2", {}, "نصب روان‌یار"),
        h("p", {}, "در مرورگرهای پشتیبانی‌شده، از منوی مرورگر گزینهٔ نصب یا افزودن به صفحهٔ اصلی را انتخاب کنید. روان‌یار برای ورود و استفاده به اینترنت نیاز دارد.")),
    );
  },
};
