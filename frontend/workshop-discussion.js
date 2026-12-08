import { api, busy, confirmAction, field, h } from "./lib.js";

const TOPICS = {
  observations: "مشاهده‌ها و برداشت‌ها",
  hypotheses: "فرضیه‌های جایگزین",
  methods: "روش بررسی",
  evidence: "شواهد و محدودیت‌ها",
};
const notice = "مدرس فقط موضوعی را می‌بیند که دست‌کم پنج شرکت‌کننده پیشنهاد داده‌اند.";

export function workshopDiscussion(identity, organizer = false) {
  const path = `${organizer ? "/therapist" : ""}/workshops/${encodeURIComponent(identity)}/discussion`;
  const summary = h("summary", {}, organizer ? "موضوع‌های پیشنهادی گروه" : "پیشنهاد موضوع گفت‌وگو");
  const body = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, body);
  let latest = 0;
  async function load() {
    const request = ++latest;
    const state = await api("GET", path);
    if (!panel.open || !panel.isConnected || request !== latest) return;
    if (organizer) {
      body.replaceChildren(h("p", {}, notice), state.topics.length
        ? h("ul", { class: "docs" }, state.topics.map((topic) => h("li", {}, TOPICS[topic])))
        : h("p", { class: "muted" }, "در حال حاضر موضوعی برای نمایش وجود ندارد."));
      return;
    }
    const select = h("select", { required: true }, h("option", { value: "" }, "انتخاب موضوع"),
      Object.entries(TOPICS).map(([id, title]) => h("option", { value: id }, title)));
    select.value = state.topic ?? "";
    const save = h("button", { class: "btn ghost small", type: "submit" }, "ارسال پیشنهاد");
    const clear = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(clear, async () => {
      await api("DELETE", path);
      if (panel.isConnected && panel.open) await load();
    }) }, "پس گرفتن پیشنهاد");
    const form = h("form", { class: "stack", onsubmit: async (event) => {
      event.preventDefault();
      const topic = select.value;
      if (!await confirmAction("پیشنهاد موضوع گفت‌وگو", notice, "تأیید پیشنهاد") || !form.isConnected) return;
      await busy(save, async () => {
        await api("PUT", path, { topic, version: state.version });
        if (panel.isConnected && panel.open) await load();
      });
    } }, field("موضوع آموزشی", select), h("div", {}, save));
    body.replaceChildren(h("p", {}, notice),
      state.topic && h("p", {}, "پیشنهاد شما: ", TOPICS[state.topic]),
      state.can_share && form, state.topic && clear);
  }
  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, load);
    else {
      latest++;
      body.replaceChildren();
    }
  });
  return panel;
}
