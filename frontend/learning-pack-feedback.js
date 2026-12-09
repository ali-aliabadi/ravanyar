import { api, busy, field, h } from "./lib.js";

export function anonymousFeedback(path, edition) {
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
