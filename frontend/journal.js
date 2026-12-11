import { api, busy, confirmAction, download, fa, faDateTime, field, h, tehranDay, toast } from "./lib.js";
import { journalShareButton } from "./journal-sharing.js";
import { journalTranscription } from "./journal-transcription.js";
import { moodCheckIn } from "./mood-checkin.js";
import { voiceComposer } from "./voice-journal.js";
import { dayLabel, shiftDay } from "./planner-dates.js";

const PATH = "/me/journal";
const PAGE_SIZE = 20; // matches api_journal.py
const CATEGORIES = { work: "کار و تحصیل", relationships: "روابط", sleep: "خواب", other: "موضوع‌های دیگر" };
let cleanup;

function categorySelect(empty, selected = "") {
  return h("select", { name: "category" }, h("option", { value: "" }, empty),
    Object.entries(CATEGORIES).map(([value, label]) =>
      h("option", { value, selected: value === selected }, label)));
}

function activityPanel(openCategory) {
  const summary = h("summary", {}, "روند دسته‌های یادداشت");
  const content = h("div", { class: "stack", "aria-live": "polite" });
  const panel = h("details", { class: "card" }, summary, content);
  let latest = 0;

  async function load() {
    const request = ++latest;
    const windows = await api("GET", `${PATH}/activity`);
    if (!panel.isConnected || !panel.open || request !== latest) return;
    const refresh = h("button", { class: "btn ghost small", type: "button",
      onclick: () => busy(refresh, load) }, "بازخوانی روند");
    const recurring = Object.entries(CATEGORIES).flatMap(([category, label]) => {
      const counts = windows.map((window) => window.categories[category]);
      const weeks = counts.filter((count) => count > 0).length;
      if (weeks < 2) return [];
      const total = counts.reduce((sum, count) => sum + count, 0);
      return [h("li", {}, h("button", { class: "btn ghost small", type: "button",
        onclick: () => openCategory(category) }, label),
      h("small", { class: "muted" }, `${fa(total)} یادداشت در ${fa(weeks)} هفته`))];
    });
    const periods = windows.map((window) => {
      const counts = Object.entries(CATEGORIES).map(([category, label]) => [label, window.categories[category]]);
      counts.push(["بدون دسته", window.uncategorized]);
      const used = counts.filter(([, count]) => count > 0);
      return h("li", { class: "stack" },
        h("strong", {}, `${dayLabel(window.start_on)} تا ${dayLabel(window.end_on)}`),
        used.length ? h("ul", { class: "docs" }, used.map(([label, count]) =>
          h("li", {}, `${label} · ${fa(count)} یادداشت`))) : h("small", {}, "یادداشتی ثبت نشده است."));
    });
    content.replaceChildren(h("p", {}, "تعداد یادداشت‌ها بر اساس دسته‌هایی که در ۲۸ روز اخیر انتخاب کرده‌اید."),
      ...(recurring.length ? [h("section", { class: "stack" }, h("h3", {}, "دسته‌های ثبت‌شده در چند هفته"),
        h("ul", { class: "docs" }, recurring))] : []),
      h("ul", { class: "docs" }, periods), h("div", {}, refresh));
  }

  panel.addEventListener("toggle", () => {
    if (panel.open) busy(summary, load);
    else {
      latest++;
      content.replaceChildren();
    }
  });
  return panel;
}

function calendarReminder() {
  const today = tehranDay(Date.now());
  const day = h("input", { type: "date", min: today, max: shiftDay(today, 60), required: true });
  day.value = shiftDay(today, 1);
  const at = h("input", { type: "time", required: true });
  const frequency = h("select", {},
    h("option", { value: "daily" }, "هر روز تا چهار هفته"),
    h("option", { value: "weekly" }, "هفته‌ای یک بار تا هشت هفته"));
  const save = h("button", { type: "submit", class: "btn ghost small" }, "دریافت فایل تقویم");
  const form = h("form", { class: "stack" },
    field("روز شروع", day), field("ساعت به وقت تهران", at), field("تکرار", frequency),
    h("p", { class: "muted" }, "فایل را در تقویم خود باز کنید. عنوان اعلان «یادآور شخصی» است."),
    h("div", {}, save));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    busy(save, () => download(`${PATH}/reminder`, "reminder.ics", {
      method: "POST", body: { start_on: day.value, at: at.value, frequency: frequency.value },
    }));
  });
  return h("details", { class: "card" }, h("summary", {}, "یادآور نوشتن در تقویم"), form);
}

function voiceTextEditor(path, initial, prepareSummary, transcriptionVersion) {
  const text = h("textarea", { rows: 4, maxlength: 4000, dir: "auto" });
  text.value = initial;
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ متن صوت");
  const prepare = h("button", { type: "button", class: "btn ghost small", disabled: !initial.trim() },
    "آماده‌کردن یادداشت متنی جداگانه");
  text.addEventListener("input", () => { prepare.disabled = !text.value.trim(); });
  prepare.addEventListener("click", () => {
    if (text.value.trim()) prepareSummary(text.value.trim());
  });
  const transcription = transcriptionVersion && journalTranscription(path, transcriptionVersion, (body) => {
    const combined = [text.value.trimEnd(), body].filter(Boolean).join("\n\n");
    if (combined.length > text.maxLength) {
      toast("متن بیش از اندازه بلند است. می‌توانید بخشی از پیش‌نویس را کپی کنید.");
      return false;
    }
    text.value = combined;
    prepare.disabled = false;
    text.focus();
    return true;
  });
  const form = h("form", { class: "stack" }, field("متن خصوصی همراه یادداشت صوتی", text),
    h("div", { class: "row" }, save, prepare), transcription?.panel);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const body = text.value.trim();
    busy(save, async () => {
      await api("PUT", `${path}/audio-text`, { body });
      if (form.isConnected) toast("متن خصوصی ذخیره شد.", true);
    });
  });
  return { form, dispose: transcription?.dispose };
}

function privateTextEditor(path, opened, refresh) {
  const edit = h("button", { class: "btn ghost small", type: "button" }, "ویرایش متن یادداشت");
  const mount = h("div", { class: "stack" }, h("div", {}, edit));
  const status = h("p", { class: "muted", role: "status" });
  edit.addEventListener("click", () => busy(edit, async () => {
    const { active } = await api("GET", `${path}/share`);
    if (!mount.isConnected) return;
    if (active) {
      status.textContent = "برای ویرایش، ابتدا دسترسی درمانگر را پس بگیرید یا تا پایان آن صبر کنید.";
      if (!status.isConnected) mount.append(status);
      return;
    }
    const text = h("textarea", { required: true, maxlength: 4000, rows: 5, dir: "auto" });
    text.value = opened.body;
    const save = h("button", { class: "btn primary small", type: "submit" }, "ذخیرهٔ متن");
    const cancel = h("button", { class: "btn ghost small", type: "button", onclick: () => {
      mount.replaceChildren(h("div", {}, edit));
      edit.focus();
    } }, "لغو ویرایش");
    const form = h("form", { class: "stack" }, field("متن خصوصی یادداشت", text),
      h("div", { class: "row" }, save, cancel));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(save, async () => {
        try {
          await api("PUT", `${path}/text`, { body: text.value.trim(), revision: opened.revision });
        } catch (error) {
          if (error.status !== 409) throw error;
          if (form.isConnected) toast("یادداشت را دوباره باز کنید و متن و وضعیت اشتراک را بررسی کنید.");
          return;
        }
        if (!form.isConnected) return;
        toast("متن خصوصی ذخیره شد.", true);
        await refresh();
      });
    });
    mount.replaceChildren(form);
    text.focus();
  }));
  return mount;
}

export function leaveJournal() {
  cleanup?.();
  cleanup = undefined;
}

async function renderJournal(view) {
  const text = h("textarea", { required: true, maxlength: 4000, rows: 5, dir: "auto" });
  const category = categorySelect("بدون دسته");
  const filter = categorySelect("همهٔ دسته‌ها");
  const exactDay = h("option", { value: "day", hidden: true, disabled: true });
  const period = h("select", { name: "history_days" }, h("option", { value: "" }, "همهٔ تاریخ‌ها"),
    [7, 28, 90].map((days) => h("option", { value: days }, `${fa(days)} روز اخیر`)), exactDay);
  const save = h("button", { class: "btn primary", type: "submit" }, "ذخیرهٔ یادداشت");
  const list = h("div", { class: "stack" });
  const detail = h("div", { hidden: true });
  const panel = h("section", { class: "card stack" }, h("h2", {}, "یادداشت‌های شما"),
    h("div", { class: "row" }, field("فیلتر دسته", filter), field("بازهٔ یادداشت‌ها (تهران)", period)), list, detail);
  const form = h("form", { class: "card stack" }, field("یادداشت تازه", text),
    field("دستهٔ خصوصی", category), h("div", {}, save));
  let page = 1;
  let selection = 0;
  let pageRequest = 0;
  let playbackUrl;
  let closeTranscription;
  let voice;
  let selectedDay = null;
  const mood = moodCheckIn(openMoodDay);
  let active = true;
  cleanup = () => {
    active = false;
    pageRequest++;
    voice?.dispose();
    mood.dispose();
    closeEntry();
  };

  function closeEntry() {
    selection++;
    closeTranscription?.();
    closeTranscription = undefined;
    const player = detail.querySelector("audio");
    if (player) {
      player.pause();
      player.removeAttribute("src");
      player.load();
    }
    if (playbackUrl) URL.revokeObjectURL(playbackUrl);
    playbackUrl = undefined;
    detail.hidden = true;
    detail.replaceChildren();
  }

  function prepareSummary(body) {
    if (text.value.trim()) {
      toast("ابتدا پیش‌نویس یادداشت تازه را ذخیره یا پاک کنید.");
    } else {
      text.value = body;
      toast("متن آماده است. می‌توانید آن را ویرایش و به‌صورت یک یادداشت خصوصی ذخیره کنید.", true);
    }
    text.focus();
  }

  async function openEntry(entry) {
    closeEntry();
    const request = selection;
    const path = `${PATH}/${encodeURIComponent(entry.id)}`;
    const opened = await api("GET", path);
    if (request !== selection || !panel.isConnected) return;
    const close = h("button", { class: "btn ghost small", type: "button", onclick: closeEntry }, "بستن");
    const remove = h("button", { class: "btn danger small", type: "button" }, "حذف یادداشت");
    const label = categorySelect("بدون دسته", opened.category ?? "");
    const apply = h("button", { class: "btn ghost small", type: "submit" }, "ذخیرهٔ دسته");
    const relabel = h("form", { class: "row" }, field("دستهٔ خصوصی", label), apply);
    relabel.addEventListener("submit", (event) => {
      event.preventDefault();
      busy(apply, async () => {
        await api("PUT", `${path}/category`, { category: label.value || null });
        if (request === selection && panel.isConnected) await showPage(page);
      });
    });
    remove.addEventListener("click", async () => {
      const ok = await confirmAction("حذف یادداشت", "این یادداشت برای همیشه حذف می‌شود.", "حذف یادداشت");
      if (!ok || !panel.isConnected) return;
      await busy(remove, async () => {
        await api("DELETE", path);
        await showPage(page);
      });
    });
    let content = h("p", { dir: "auto" }, opened.body);
    let voiceText;
    if (opened.audio_format) {
      const [response, availability] = await Promise.all([
        api("GET", `${path}/audio`, undefined, { raw: true }), voiceAvailability,
      ]);
      const clip = await response.blob();
      if (request !== selection || !panel.isConnected) return;
      playbackUrl = URL.createObjectURL(clip);
      content = h("audio", { class: "journal-audio", controls: true, src: playbackUrl,
        "aria-label": "پخش یادداشت صوتی" });
      voiceText = voiceTextEditor(path, opened.body, prepareSummary, availability?.transcription_version);
      closeTranscription = voiceText.dispose;
    }
    detail.replaceChildren(h("article", { class: "note stack" },
      h("h3", {}, faDateTime(opened.created_at)), content,
      voiceText?.form,
      !opened.audio_format && privateTextEditor(path, opened, () => openEntry(entry)),
      relabel,
      journalShareButton(path, opened.revision, { voice: Boolean(opened.audio_format) }),
      h("div", { class: "row" }, close, remove)));
    detail.hidden = false;
  }

  async function showPage(number) {
    const request = ++pageRequest;
    closeEntry();
    const { items, count } = filter.value || period.value
      ? await api("POST", `${PATH}/browse?page=${number}`, {
        category: filter.value || null, days: Number(period.value) || null,
        day: period.value === "day" ? selectedDay : null,
      })
      : await api("GET", `${PATH}?page=${number}`);
    if (request !== pageRequest || !panel.isConnected) return;
    if (!items.length && number > 1) return showPage(number - 1);
    page = number;
    const rows = items.map((entry) => {
      const button = h("button", { class: "btn ghost small", type: "button" }, "باز کردن");
      button.addEventListener("click", () => busy(button, () => openEntry(entry)));
      return h("li", {}, h("div", { class: "meta" },
        h("time", { datetime: entry.created_at }, faDateTime(entry.created_at)),
        entry.audio_format && h("small", {}, "صوتی")), button);
    });
    const pageButton = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => showPage(target)) }, label);
    list.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, period.value ? "یادداشتی با این فیلترها پیدا نشد."
        : filter.value ? "یادداشتی در این دسته نیست." : "هنوز یادداشتی ننوشته‌اید."),
    h("div", { class: "row" }, page > 1 && pageButton(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && pageButton(page + 1, "صفحهٔ بعد")));
  }

  function showLatest() {
    filter.value = "";
    if (period.value === "day") period.value = "";
    return showPage(1);
  }

  function showFilteredPage(control) {
    list.replaceChildren();
    return busy(control, () => showPage(1));
  }
  filter.addEventListener("change", () => showFilteredPage(filter));
  period.addEventListener("change", () => showFilteredPage(period));

  async function openCategory(value) {
    filter.value = value;
    period.value = "28";
    await showFilteredPage(filter);
    if (filter.isConnected) filter.focus();
  }

  async function openMoodDay(day) {
    selectedDay = day;
    exactDay.textContent = dayLabel(day);
    exactDay.hidden = exactDay.disabled = false;
    filter.value = "";
    period.value = "day";
    await showFilteredPage(period);
    if (period.isConnected) period.focus();
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const body = text.value.trim();
    if (!body) return;
    const chosen = category.value;
    busy(save, async () => {
      await api("POST", PATH, { body, category: chosen || null });
      if (text.value.trim() === body) text.value = "";
      if (category.value === chosen) category.value = "";
      if (panel.isConnected) await showLatest();
    });
  });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "دفترچهٔ خصوصی"),
    h("p", { class: "muted" }, "یادداشت‌ها خصوصی هستند. شما می‌توانید یک متن را با درمانگر خود به اشتراک بگذارید."),
    h("a", { class: "btn ghost small", href: "#find" }, "یافتن درمانگر")),
    mood.panel, form, calendarReminder(), activityPanel(openCategory), panel);
  const voiceAvailability = api("GET", `${PATH}/audio`).catch(() => null);
  const addVoice = voiceAvailability.then((availability) => {
    if (!active || !panel.isConnected || (!availability?.enabled && !availability?.preview)) return;
    voice = availability.enabled ? voiceComposer(showLatest, categorySelect("بدون دسته")) : voiceComposer();
    panel.before(voice.panel);
  });
  await Promise.all([showPage(1), addVoice]);
}

export const journalTab = { id: "journal", label: "دفترچهٔ خصوصی", render: renderJournal };
