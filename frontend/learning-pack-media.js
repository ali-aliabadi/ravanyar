import { api, busy, h } from "./lib.js";

export const PACK_AUDIO = {
  "listening-cues-v1": "تمرین شنیدن با فاصله‌های کوتاه",
  "listening-pauses-v1": "تمرین شنیدن با مکث‌های بلندتر",
};
export const PACK_VIDEO = { "visual-cues-v1": "تمرین دنبال کردن نشانهٔ دیداری" };

let releaseMedia;

export function leaveLearningPackMedia() {
  releaseMedia?.();
  releaseMedia = undefined;
}

function packPlayer(title, path, kind, label, instruction) {
  if (!title) return null;
  const panel = h("div", { class: "stack" });
  const load = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(load, async () => {
    const response = await api("GET", path, null, { raw: true });
    const clip = await response.blob();
    if (!panel.isConnected) return;
    leaveLearningPackMedia();
    const src = URL.createObjectURL(clip);
    const player = h(kind, { class: "learning-pack-media", controls: true, playsinline: true,
      src, "aria-label": title });
    const code = kind === "video" && response.headers.get("X-Ravanyar-Video-Code");
    const playback = code ? h("div", { class: "learning-video-player" }, player,
      h("code", { class: "learning-video-code", dir: "ltr", title: "شناسهٔ نسخهٔ شخصی" }, code)) : player;
    releaseMedia = () => {
      player.pause();
      player.removeAttribute("src");
      player.load();
      playback.remove();
      URL.revokeObjectURL(src);
      load.hidden = false;
    };
    load.hidden = true;
    panel.append(playback);
    player.focus();
  }) }, label);
  panel.append(h("h2", {}, title), ...(instruction ? [h("p", {}, instruction)] : []), load);
  return panel;
}

export function packAudio(identity, path) {
  return packPlayer(PACK_AUDIO[identity], path, "audio", "باز کردن صوت تمرین");
}

export function packVideo(identity, path) {
  return packPlayer(PACK_VIDEO[identity], path, "video", "باز کردن ویدئوی تمرین",
    "جابه‌جایی دایرهٔ پررنگ را دنبال کنید. این ویدئو صدا ندارد.");
}
