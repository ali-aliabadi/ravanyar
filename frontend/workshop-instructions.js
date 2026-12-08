import { api, busy, field, h, toast } from "./lib.js";

export function workshopInstructions(path, { edit = false, hybrid = false } = {}) {
  const summary = h("summary", {}, "راهنمای حضور در کارگاه");
  const content = h("div", { class: "stack" });
  const details = h("details", {}, summary, content);
  let latest = 0;
  details.addEventListener("toggle", () => {
    const request = ++latest;
    content.replaceChildren();
    if (!details.open) return;
    busy(summary, async () => {
      const { text } = await api("GET", path);
      if (request !== latest || !details.isConnected || !details.open) return;
      if (!edit) {
        content.append(h("p", { class: "workshop-instructions", dir: "auto" },
          text || "هنوز راهنمای حضور ثبت نشده است."));
        return;
      }
      const input = h("textarea", { rows: 3, dir: "auto", maxlength: 2000 });
      input.value = text;
      const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ راهنما");
      const hint = hybrid ? "نشانی حضوری و راه ورود آنلاین را جداگانه بنویسید. این متن فقط برای افراد دارای رزرو فعال نمایش داده می‌شود."
        : "فقط کسانی که صندلی فعال دارند این متن را می‌بینند.";
      const form = h("form", { class: "stack" },
        field("راهنمای حضور", input, hint),
        h("div", {}, save));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        busy(save, async () => {
          await api("PUT", path, { text: input.value.trim() });
          if (form.isConnected) toast("راهنمای حضور ذخیره شد.", true);
        });
      });
      content.append(form);
    });
  });
  return details;
}
