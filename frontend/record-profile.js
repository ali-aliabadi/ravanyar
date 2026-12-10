import { api, busy, confirmAction, faDateTime, field, h, toast } from "./lib.js";
import { listingPanel } from "./catalog-listing.js";

const PATH = "/me/record/profile";
const FIELD_LABELS = { goals: "هدف‌های من", background: "پیشینه و اطلاعات مرتبط", medications: "یادداشت داروها" };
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
    const historyList = h("div", { class: "stack", "aria-live": "polite" });
    const summary = h("summary", {}, "تاریخچهٔ تغییرات اطلاعات شخصی");
    const history = h("details", { class: "card" }, summary);
    const loadHistory = listingPanel(historyList, `${PATH}/history`, (event) =>
      h("article", { class: "card stack" },
        h("time", { datetime: event.changed_at }, faDateTime(event.changed_at)),
        h("ul", {}, Object.entries(event.cleared).map(([name, removed]) =>
          h("li", {}, `${FIELD_LABELS[name]} ${removed ? "پاک شد" : "به‌روز شد"}`)))),
    "هنوز تغییری ثبت نشده است.");
    history.addEventListener("toggle", () => {
      if (!history.open) {
        historyList.replaceChildren();
        historyList.remove();
        return;
      }
      history.append(historyList);
      busy(null, () => loadHistory(1));
    });

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        const changes = Object.fromEntries(Object.entries(inputs).map(([name, input]) => [name, input.value.trim()]));
        clear.disabled = true;
        try {
          await api("PUT", PATH, changes);
          if (form.isConnected) toast("اطلاعات ذخیره شد.", true);
          if (historyList.isConnected) await loadHistory(1);
        } finally {
          clear.disabled = false;
        }
      });
    });
    clear.addEventListener("click", async () => {
      const ok = await confirmAction("پاک کردن اطلاعات شخصی",
        "هدف‌ها، پیشینه، یادداشت داروها و تاریخچهٔ تغییراتشان از این بخش پاک می‌شوند.", "پاک کردن اطلاعات");
      if (!ok || !form.isConnected) return;
      await busy(clear, async () => {
        save.disabled = true;
        try {
          await api("PUT", PATH, { goals: "", background: "", medications: "" });
          if (!form.isConnected) return;
          for (const input of Object.values(inputs)) input.value = "";
          toast("اطلاعات شخصی پاک شد.", true);
          if (historyList.isConnected) await loadHistory(1);
        } finally {
          save.disabled = false;
        }
      });
    });
    body.replaceChildren(form, history);
    inputs.goals.focus({ preventScroll: true });
  }));
  closed();
  return panel;
}
