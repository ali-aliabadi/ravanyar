import { api, busy, confirmAction, field, h, toast } from "./lib.js";

const PATH = "/me/record/profile";
let dismiss;

export function leaveRecordProfile() {
  dismiss?.();
  dismiss = undefined;
}

export function recordProfilePanel() {
  const body = h("div", { class: "stack" });
  const panel = h("section", { class: "card stack" }, h("h2", {}, "اطلاعات شخصی پرونده"),
    h("p", { class: "muted" }, "این بخش فقط برای شما قابل مشاهده است."), body);
  const open = h("button", { class: "btn ghost small", type: "button" }, "باز کردن اطلاعات شخصی");
  const closed = () => body.replaceChildren(h("div", {}, open));
  let active = true;
  dismiss = () => {
    active = false;
    closed();
  };
  open.addEventListener("click", () => busy(open, async () => {
    const profile = await api("GET", PATH);
    if (!active || !body.isConnected) return;
    const inputs = {
      goals: h("textarea", { name: "goals", rows: 3, maxlength: 1000, dir: "auto" }),
      background: h("textarea", { name: "background", rows: 4, maxlength: 2000, dir: "auto" }),
      medications: h("textarea", { name: "medications", rows: 3, maxlength: 1000, dir: "auto" }),
    };
    for (const [name, input] of Object.entries(inputs)) input.value = profile[name];
    const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ اطلاعات");
    const clear = h("button", { class: "btn danger small", type: "button" }, "پاک کردن اطلاعات شخصی");
    const close = h("button", { class: "btn ghost small", type: "button", onclick: () => {
      closed();
      open.focus();
    } }, "بستن");
    const form = h("form", { class: "stack" }, field("هدف‌های من", inputs.goals),
      field("پیشینه و اطلاعات مرتبط", inputs.background),
      field("یادداشت داروها (به گفتهٔ شما)", inputs.medications),
      h("div", { class: "row" }, save, close, clear));

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        const changes = Object.fromEntries(Object.entries(inputs).map(([name, input]) => [name, input.value.trim()]));
        clear.disabled = true;
        try {
          await api("PUT", PATH, changes);
          if (form.isConnected) toast("اطلاعات ذخیره شد.", true);
        } finally {
          clear.disabled = false;
        }
      });
    });
    clear.addEventListener("click", async () => {
      const ok = await confirmAction("پاک کردن اطلاعات شخصی",
        "هدف‌ها، پیشینه و یادداشت داروها از این بخش پاک می‌شوند.", "پاک کردن اطلاعات");
      if (!ok || !form.isConnected) return;
      await busy(clear, async () => {
        save.disabled = true;
        try {
          await api("PUT", PATH, { goals: "", background: "", medications: "" });
          if (!form.isConnected) return;
          for (const input of Object.values(inputs)) input.value = "";
          toast("اطلاعات شخصی پاک شد.", true);
        } finally {
          save.disabled = false;
        }
      });
    });
    body.replaceChildren(form);
    inputs.goals.focus({ preventScroll: true });
  }));
  closed();
  return panel;
}
