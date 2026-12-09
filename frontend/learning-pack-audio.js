import { api, busy, h } from "./lib.js";

export const PACK_AUDIO = {
  "listening-cues-v1": "تمرین شنیدن با فاصله‌های کوتاه",
  "listening-pauses-v1": "تمرین شنیدن با مکث‌های بلندتر",
};

let releaseAudio;

export function leaveLearningPackAudio() {
  releaseAudio?.();
  releaseAudio = undefined;
}

export function packAudio(identity, path) {
  const title = PACK_AUDIO[identity];
  if (!title) return null;
  const panel = h("div", { class: "stack" });
  const load = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(load, async () => {
    const response = await api("GET", path, null, { raw: true });
    const clip = await response.blob();
    if (!panel.isConnected) return;
    leaveLearningPackAudio();
    const src = URL.createObjectURL(clip);
    const player = h("audio", { controls: true, src, "aria-label": title });
    releaseAudio = () => {
      player.pause();
      player.removeAttribute("src");
      player.load();
      player.remove();
      URL.revokeObjectURL(src);
      load.hidden = false;
    };
    load.hidden = true;
    panel.append(player);
    player.focus();
  }) }, "باز کردن صوت تمرین");
  panel.append(h("h2", {}, title), load);
  return panel;
}
