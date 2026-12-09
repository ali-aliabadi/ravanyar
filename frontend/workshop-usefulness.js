import { api, busy, field, h } from "./lib.js";

const REPORT = {
  collecting: "مهلت ثبت بازخورد هنوز تمام نشده است.",
  suppressed: "برای نمایش نتیجه، پاسخ کافی در هر دو گروه ثبت نشده است.",
  mostly_helpful: "بیشتر پاسخ‌ها کارگاه را مفید دانسته‌اند.",
  mixed: "پاسخ‌ها دربارهٔ مفید بودن کارگاه متفاوت بوده‌اند.",
  mostly_unhelpful: "بیشتر پاسخ‌ها کارگاه را مفید ندانسته‌اند.",
};

function surveyPanel(title, path, render) {
  const body = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", { class: "card" }, h("summary", {}, title), body);
  let latest = 0;
  panel.addEventListener("toggle", () => {
    const request = ++latest;
    body.replaceChildren();
    if (!panel.open) return;
    busy(null, async () => {
      const state = await api("GET", path);
      if (panel.isConnected && panel.open && request === latest) render(body, state);
    });
  });
  return panel;
}

export function workshopUsefulness(id) {
  const path = `/workshops/${encodeURIComponent(id)}/usefulness`;
  const saved = () => h("p", { role: "status" }, "پاسخ ناشناس ثبت شد.");
  return surveyPanel("بازخورد ناشناس کارگاه", path, (body, state) => {
    if (state.submitted) {
      body.append(saved());
      return;
    }
    if (!state.open) {
      body.append(h("p", {}, "مهلت هفت‌روزهٔ ثبت بازخورد به پایان رسیده است."));
      return;
    }
    const answer = h("select", { name: "workshop_usefulness", required: true },
      h("option", { value: "" }, "انتخاب کنید"), h("option", { value: "yes" }, "مفید بود"),
      h("option", { value: "no" }, "مفید نبود"));
    const send = h("button", { class: "btn primary small", type: "submit" }, "ثبت پاسخ ناشناس");
    const form = h("form", { class: "stack" }, field("آیا این کارگاه برای یادگیری شما مفید بود؟", answer),
      h("p", { class: "muted" }, "پس از پایان مهلت هفت‌روزه، برگزارکننده فقط نتیجهٔ کلی را در صورت کافی بودن پاسخ‌ها می‌بیند. پاسخ شما قابل پس‌گرفتن نیست."),
      h("div", {}, send));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!answer.value) return;
      busy(send, async () => {
        await api("POST", path, { version: state.version, helpful: answer.value === "yes" });
        if (form.isConnected) body.replaceChildren(saved());
      });
    });
    body.append(form);
  });
}

export function workshopUsefulnessReport(id) {
  return surveyPanel("نتیجهٔ کلی بازخورد کارگاه", `/therapist/workshops/${encodeURIComponent(id)}/usefulness`,
    (body, { band }) => body.append(h("p", { role: "status" }, REPORT[band])));
}
