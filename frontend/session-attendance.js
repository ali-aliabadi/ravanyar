import { api, busy, field, h, toast } from "./lib.js";

const RESULTS = {
  "": "هنوز ثبت نشده",
  held: "جلسه برگزار شد",
  did_not_take_place: "جلسه برگزار نشد",
  interrupted: "جلسه نیمه‌تمام ماند",
};

export async function renderSessionAttendance(view, id, therapist) {
  const path = `/bookings/${encodeURIComponent(id)}/attendance`;
  const panel = h("section", { class: "card stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "وضعیت برگزاری جلسه"),
    h("a", { class: "btn ghost small", href: therapist ? "#notes" : "#bookings" },
      therapist ? "بازگشت به خلاصه‌ها" : "بازگشت به نوبت‌ها")), panel);
  const { result } = await api("GET", path);
  if (!panel.isConnected) return;
  if (!therapist) {
    panel.replaceChildren(h("p", {}, RESULTS[result ?? ""]));
    return;
  }

  const input = h("select", {}, Object.entries(RESULTS).map(([value, label]) => h("option", { value }, label)));
  input.value = result ?? "";
  const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ وضعیت");
  const form = h("form", { class: "stack" },
    h("p", { class: "muted" }, "مراجع می‌تواند وضعیت ثبت‌شده را در نوبت‌های خود ببیند."),
    field("نتیجهٔ جلسه", input), h("div", {}, save));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const result = input.value || null;
    busy(save, async () => {
      await api("PUT", path, { result });
      if (panel.isConnected) toast("وضعیت جلسه ذخیره شد.", true);
    });
  });
  panel.replaceChildren(form);
}
