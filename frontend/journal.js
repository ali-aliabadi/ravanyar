import { api, busy, confirmAction, faDateTime, field, h } from "./lib.js";
import { journalShareButton } from "./journal-sharing.js";
import { moodCheckIn } from "./mood-checkin.js";
import { voiceComposer } from "./voice-journal.js";

const PATH = "/me/journal";
const PAGE_SIZE = 20; // matches api_journal.py
let cleanup;

export function leaveJournal() {
  cleanup?.();
  cleanup = undefined;
}

async function renderJournal(view) {
  const text = h("textarea", { required: true, maxlength: 4000, rows: 5, dir: "auto" });
  const save = h("button", { class: "btn primary", type: "submit" }, "ذخیرهٔ یادداشت");
  const list = h("div", { class: "stack" });
  const detail = h("div", { hidden: true });
  const panel = h("section", { class: "card stack" }, h("h2", {}, "یادداشت‌های شما"), list, detail);
  const form = h("form", { class: "card stack" }, field("یادداشت تازه", text), h("div", {}, save));
  let page = 1;
  let selection = 0;
  let pageRequest = 0;
  let playbackUrl;
  let voice;
  const mood = moodCheckIn();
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

  async function openEntry(entry) {
    closeEntry();
    const request = selection;
    const path = `${PATH}/${encodeURIComponent(entry.id)}`;
    const opened = await api("GET", path);
    if (request !== selection || !panel.isConnected) return;
    const close = h("button", { class: "btn ghost small", type: "button", onclick: closeEntry }, "بستن");
    const remove = h("button", { class: "btn danger small", type: "button" }, "حذف یادداشت");
    remove.addEventListener("click", async () => {
      const ok = await confirmAction("حذف یادداشت", "این یادداشت برای همیشه حذف می‌شود.", "حذف یادداشت");
      if (!ok || !panel.isConnected) return;
      await busy(remove, async () => {
        await api("DELETE", path);
        await showPage(page);
      });
    });
    let content = h("p", { dir: "auto" }, opened.body);
    if (opened.audio_format) {
      const response = await api("GET", `${path}/audio`, undefined, { raw: true });
      const clip = await response.blob();
      if (request !== selection || !panel.isConnected) return;
      playbackUrl = URL.createObjectURL(clip);
      content = h("audio", { class: "journal-audio", controls: true, src: playbackUrl,
        "aria-label": "پخش یادداشت صوتی" });
    }
    detail.replaceChildren(h("article", { class: "note stack" },
      h("h3", {}, faDateTime(opened.created_at)), content,
      !opened.audio_format && journalShareButton(path),
      h("div", { class: "row" }, close, remove)));
    detail.hidden = false;
  }

  async function showPage(number) {
    const request = ++pageRequest;
    closeEntry();
    const { items, count } = await api("GET", `${PATH}?page=${number}`);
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
      : h("p", { class: "muted" }, "هنوز یادداشتی ننوشته‌اید."),
    h("div", { class: "row" }, page > 1 && pageButton(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && pageButton(page + 1, "صفحهٔ بعد")));
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const body = text.value.trim();
    if (!body) return;
    busy(save, async () => {
      await api("POST", PATH, { body });
      if (text.value.trim() === body) text.value = "";
      await showPage(1);
    });
  });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "دفترچهٔ خصوصی"),
    h("p", { class: "muted" }, "یادداشت‌ها خصوصی هستند. شما می‌توانید یک متن را با درمانگر خود به اشتراک بگذارید.")),
  mood.panel, form, panel);
  const addVoice = api("GET", `${PATH}/audio`).catch(() => null).then((availability) => {
    if (!availability?.enabled || !active || !panel.isConnected) return;
    voice = voiceComposer(() => showPage(1));
    panel.before(voice.panel);
  });
  await Promise.all([showPage(1), addVoice]);
}

export const journalTab = { id: "journal", label: "دفترچهٔ خصوصی", render: renderJournal };
