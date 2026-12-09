import { api, busy, field, h, tehranDay, toast } from "./lib.js";
import { dayLabel, deadlineOptions, shiftDay } from "./planner-dates.js";

export function workshopInstructions(path, { edit = false, hybrid = false } = {}) {
  const hint = hybrid ? "نشانی حضوری و راه ورود آنلاین را جداگانه بنویسید. این متن فقط برای افراد دارای رزرو فعال نمایش داده می‌شود."
    : "فقط کسانی که صندلی فعال دارند این متن را می‌بینند.";
  return workshopText(path, {
    edit, label: "راهنمای حضور در کارگاه", fieldLabel: "راهنمای حضور", hint, limit: 2000,
    empty: "هنوز راهنمای حضور ثبت نشده است.", saveLabel: "ذخیرهٔ راهنما", saved: "راهنمای حضور ذخیره شد.",
  });
}

export function workshopHandout(path, edit = false) {
  return workshopText(path, {
    edit, deadline: edit, label: "برگهٔ تمرین کارگاه", fieldLabel: "متن آموزشی", limit: 4000,
    hint: "این برگه برای شرکت‌کنندگان است. از اطلاعات مراجعان یا پروندهٔ واقعی استفاده نکنید.",
    empty: "هنوز برگهٔ تمرین ثبت نشده است.", saveLabel: "ذخیرهٔ برگه", saved: "برگهٔ تمرین ذخیره شد.",
  });
}

export function workshopBreakoutExercise(path, edit = false) {
  return workshopText(path, {
    edit, label: "تمرین گروه کوچک", fieldLabel: "متن تمرین گروهی", limit: 2000,
    hint: "این متن فقط برای افراد دارای گروه و رزرو فعال نمایش داده می‌شود.",
    empty: "هنوز تمرین گروهی ثبت نشده است.", saveLabel: "ذخیرهٔ تمرین گروهی", saved: "تمرین گروهی ذخیره شد.",
  });
}

export function workshopFollowUp(path) {
  return workshopText(path, { label: "تمرین پس از کارگاه", empty: "هنوز تمرینی ثبت نشده است.", followUp: true });
}

export function workshopRecap(path, edit = false) {
  return workshopText(path, {
    edit, label: "مرور آموزشی گفت‌وگو", fieldLabel: "نکته‌های آموزشی", limit: 2000,
    hint: "با ذخیره، این نکته‌ها به افراد دارای رزرو و حضور ثبت‌شده نمایش داده می‌شوند. نام، نقل‌قول یا اطلاعات پروندهٔ واقعی را وارد نکنید. برای حذف، متن را خالی کنید و ذخیره بزنید.",
    empty: "هنوز مروری ثبت نشده است.", saveLabel: "ذخیره و اشتراک مرور", saved: "مرور آموزشی ذخیره شد.",
    studyDraft: true,
  });
}

function workshopText(path, { edit, label, fieldLabel, hint, limit, empty, saveLabel, saved, followUp, studyDraft, deadline }) {
  const summary = h("summary", {}, label);
  const content = h("div", { class: "stack" });
  const details = h("details", {}, summary, content);
  let latest = 0;
  details.addEventListener("toggle", () => {
    const request = ++latest;
    content.replaceChildren();
    if (!details.open) return;
    busy(summary, async () => {
      const { text, revision, completed, due_on: dueOn } = await api("GET", path);
      if (request !== latest || !details.isConnected || !details.open) return;
      if (!edit) {
        content.append(h("p", { class: "workshop-text", dir: "auto" }, text || empty));
        if (followUp && dueOn) content.append(h("p", { class: "muted" }, "مهلت تمرین ",
          h("time", { datetime: dueOn }, dayLabel(dueOn))));
        if (followUp && revision) content.append(handoutCompletion(path, revision, completed), plannerDraft(dueOn));
        if (studyDraft && text) content.append(h("div", { class: "row" },
          h("a", { class: "btn ghost small", href: "#planner/new/study" }, "برنامه‌ریزی مرور کارگاه")));
        return;
      }
      const input = h("textarea", { rows: 3, dir: "auto", maxlength: limit });
      input.value = text;
      const due = deadline && h("input", { type: "date", name: "due_on" });
      if (due) due.value = dueOn || "";
      const save = h("button", { type: "submit", class: "btn ghost small" }, saveLabel);
      const form = h("form", { class: "stack" },
        field(fieldLabel, input, hint),
        due && field("مهلت تمرین به وقت تهران (اختیاری)", due, "روز پایان کارگاه یا بعد از آن را انتخاب کنید."),
        h("div", {}, save));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        busy(save, async () => {
          await api("PUT", path, { text: input.value.trim(), ...(due && { due_on: due.value || null }) });
          if (form.isConnected) toast(saved, true);
        });
      });
      content.append(form);
    });
  });
  return details;
}

function handoutCompletion(path, revision, completed) {
  const label = () => completed ? "برداشتن علامت تکمیل" : "علامت‌گذاری به‌عنوان تکمیل‌شده";
  const button = h("button", { class: "btn ghost small", type: "button",
    onclick: () => busy(button, async () => {
      await api("PUT", path, { revision, completed: !completed });
      completed = !completed;
      button.textContent = label();
    }) }, label());
  return h("div", {}, button);
}

function plannerDraft(dueOn) {
  const today = tehranDay(Date.now());
  const title = h("input", { type: "text", name: "title", required: true, maxlength: 200, dir: "auto" });
  title.value = "مرور تمرین آموزشی";
  const due = h("select", { name: "planner_due_on" });
  deadlineOptions(due, dueOn && dueOn >= today && dueOn <= shiftDay(today, 60) ? dueOn : "");
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ کار شخصی");
  const content = h("div", { class: "stack" });
  const form = h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    const name = title.value.trim();
    if (!name) return;
    busy(save, async () => {
      await api("POST", "/me/planner/tasks", { title: name, due_on: due.value || null });
      if (!form.isConnected) return;
      const open = h("a", { class: "btn ghost small", href: "#planner" }, "باز کردن برنامه‌ریز");
      content.replaceChildren(h("p", { role: "status" }, "کار شخصی ذخیره شد."), h("div", {}, open));
      open.focus();
    });
  } }, field("عنوان خصوصی", title), field("مهلت شخصی (تهران)", due), h("div", {}, save));
  content.append(form);
  return h("details", {}, h("summary", {}, "افزودن به برنامه‌ریز شخصی"), content);
}
