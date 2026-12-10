import { api, busy, field, h } from "./lib.js";

const DURATION_MS = 120000;
const AUDIO_LIMIT = 2 * 1024 * 1024;
const FORMATS = ["audio/ogg;codecs=opus", "audio/webm;codecs=opus"];

export function voiceComposer(onSaved, category) {
  const canSave = typeof onSaved === "function";
  const mimeType = FORMATS.find((format) => window.MediaRecorder?.isTypeSupported?.(format));
  const status = h("p", { class: "muted", role: "status" }, canSave
    ? "تا ۲ دقیقه. صدا فقط پس از زدن دکمهٔ ذخیره بارگذاری می‌شود."
    : "ضبط آزمایشی تا ۲ دقیقه. پیش‌نمایش فقط در همین صفحه می‌ماند.");
  const start = h("button", { class: "btn ghost", type: "button" }, "شروع ضبط");
  const stop = h("button", { class: "btn ghost", type: "button", hidden: true }, "پایان ضبط");
  const save = canSave && h("button", { class: "btn primary", type: "button" }, "ذخیرهٔ صدا");
  const localFile = !canSave && h("a", { class: "btn ghost" }, "دریافت فایل صدا");
  const discard = h("button", { class: "btn ghost", type: "button" }, "حذف پیش‌نمایش");
  const preview = h("audio", { class: "journal-audio", controls: true, "aria-label": "پیش‌نمایش یادداشت صوتی" });
  const draft = h("div", { class: "stack", hidden: true }, preview,
    localFile && h("small", { class: "muted" }, "با دریافت فایل، یک نسخهٔ صوتی روی این دستگاه ذخیره می‌شود."),
    category && field("دستهٔ خصوصی (اختیاری)", category),
    h("div", { class: "row" }, save, localFile, discard));
  const panel = h("section", { class: "card stack" }, h("h2", {}, canSave ? "یادداشت صوتی" : "پیش‌نمایش ضبط صدا"), status,
    h("div", { class: "row" }, start, stop), draft);

  let active = true;
  let recorder;
  let stream;
  let timer;
  let clip;
  let previewUrl;

  function clearDraft() {
    clip = undefined;
    preview.pause();
    preview.removeAttribute("src");
    preview.load();
    if (localFile) localFile.removeAttribute("href");
    if (category) category.value = "";
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = undefined;
    draft.hidden = true;
    start.hidden = false;
  }

  function stopCapture() {
    clearTimeout(timer);
    if (recorder && recorder.state !== "inactive") recorder.stop();
    for (const track of stream?.getTracks() || []) track.stop();
    stream = undefined;
    stop.hidden = true;
  }

  if (!mimeType || !navigator.mediaDevices?.getUserMedia) {
    start.hidden = true;
    status.textContent = "ضبط صدا در این مرورگر در دسترس نیست. می‌توانید یادداشت متنی بنویسید.";
  }
  start.addEventListener("click", async () => {
    start.disabled = true;
    status.textContent = "در انتظار اجازهٔ میکروفون…";
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!active) return stopCapture();
      recorder = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 64000 });
      let chunks = [];
      let size = 0;
      let failed = false;
      recorder.addEventListener("dataavailable", ({ data }) => {
        size += data.size;
        if (size > AUDIO_LIMIT) {
          failed = true;
          chunks = [];
          stopCapture();
        } else if (active && !failed && data.size) {
          chunks.push(data);
        }
      });
      recorder.addEventListener("error", () => {
        failed = true;
        stopCapture();
      });
      recorder.addEventListener("stop", () => {
        stopCapture();
        recorder = undefined;
        if (!active) return;
        if (failed || !size) {
          status.textContent = "پیش‌نمایش آماده نشد. دوباره تلاش کنید.";
          start.hidden = false;
          return;
        }
        clip = new Blob(chunks, { type: mimeType.split(";")[0] });
        previewUrl = URL.createObjectURL(clip);
        preview.src = previewUrl;
        if (localFile) {
          localFile.href = previewUrl;
          localFile.download = clip.type === "audio/ogg" ? "recording.ogg" : "recording.webm";
        }
        draft.hidden = false;
        status.textContent = "پیش‌نمایش آماده است.";
      });
      recorder.start(1000);
      timer = setTimeout(stopCapture, DURATION_MS);
      start.hidden = true;
      stop.hidden = false;
      status.textContent = "در حال ضبط…";
    } catch {
      stopCapture();
      status.textContent = "دسترسی به میکروفون ممکن نشد. اجازهٔ مرورگر را بررسی کنید.";
    } finally {
      start.disabled = false;
    }
  });
  stop.addEventListener("click", stopCapture);
  discard.addEventListener("click", () => {
    clearDraft();
    status.textContent = "پیش‌نمایش حذف شد.";
  });
  if (save) save.addEventListener("click", () => busy(save, async () => {
    if (!clip) return;
    const form = new FormData();
    form.append("audio", clip, clip.type === "audio/ogg" ? "memo.ogg" : "memo.webm");
    if (category?.value) form.append("category", category.value);
    discard.disabled = true;
    if (category) category.disabled = true;
    try {
      await api("POST", "/me/journal/audio", form);
      if (!active) return;
      clearDraft();
      status.textContent = "یادداشت صوتی ذخیره شد.";
      await onSaved();
    } finally {
      discard.disabled = false;
      if (category) category.disabled = false;
    }
  }));

  return { panel, dispose() {
    active = false;
    stopCapture();
    clearDraft();
  } };
}
