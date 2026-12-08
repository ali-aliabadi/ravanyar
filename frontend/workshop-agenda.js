import { api, busy, faDateTime, field, h } from "./lib.js";
import { calendarReminderDownload } from "./calendar-reminder-download.js";

export const WORKSHOP_STAGE_LABELS = {
  welcome: "آغاز و معرفی",
  example: "مرور نمونه",
  practice: "تمرین گروهی",
  discussion: "گفت‌وگو",
  wrap: "جمع‌بندی",
};

function agendaEditor(stages, submit) {
  const rows = h("div", { class: "stack" });
  const add = h("button", { class: "btn ghost small", type: "button" }, "افزودن مرحله");
  const save = h("button", { class: "btn ghost small", type: "submit" }, "ذخیرهٔ برنامهٔ کارگاه");
  const controls = [];
  function append(item = { kind: "welcome", minutes_after_start: 0 }) {
    const kind = h("select", {}, Object.entries(WORKSHOP_STAGE_LABELS).map(([id, title]) =>
      h("option", { value: id, selected: id === item.kind }, title)));
    const offset = h("input", { type: "number", min: 0, step: 1, required: true,
      value: item.minutes_after_start });
    const remove = h("button", { class: "btn ghost small", type: "button" }, "حذف مرحله");
    const row = h("div", { class: "row" }, field("مرحله", kind), field("دقیقه پس از شروع", offset), remove);
    const input = { kind, offset };
    controls.push(input);
    rows.append(row);
    add.disabled = controls.length >= 8;
    remove.addEventListener("click", () => {
      controls.splice(controls.indexOf(input), 1);
      row.remove();
      add.disabled = false;
    });
  }
  stages.forEach((stage) => append(stage));
  add.addEventListener("click", () => append());
  return h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    busy(save, () => submit(controls.map(({ kind, offset }) =>
      ({ kind: kind.value, minutes_after_start: Number(offset.value) }))));
  } }, rows, h("div", { class: "row" }, add, save));
}

export function workshopAgenda(identity, organizer = false) {
  const path = `${organizer ? "/therapist" : ""}/workshops/${encodeURIComponent(identity)}/agenda`;
  const summary = h("summary", {}, "برنامهٔ زمانی کارگاه");
  const body = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", {}, summary, body);
  let latest = 0;
  async function load() {
    const request = ++latest;
    const stages = await api("GET", path);
    if (!panel.isConnected || !panel.open || request !== latest) return;
    if (organizer) {
      body.replaceChildren(agendaEditor(stages, async (updated) => {
        await api("PUT", path, { stages: updated });
        if (panel.isConnected && panel.open) await load();
      }));
      return;
    }
    const rows = stages.map((stage) => h("li", {},
      h("strong", {}, WORKSHOP_STAGE_LABELS[stage.kind]),
      h("time", { datetime: stage.start_at }, faDateTime(stage.start_at))));
    body.replaceChildren(rows.length ? h("ol", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز برنامهٔ زمانی برای این کارگاه ثبت نشده است."));
    if (stages.some((stage) => Date.parse(stage.start_at) > Date.now())) {
      body.append(calendarReminderDownload(`${path}/calendar`, "workshop-stages.ics", "در زمان شروع مرحله"));
    }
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
