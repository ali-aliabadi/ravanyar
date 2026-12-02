// SPEC-0005: a booked session's call, on our own LiveKit server. The LiveKit client is
// vendored (ADR 0007) and loaded only here. Nothing about the call is logged or stored.
import { api, chip, h, toast } from "./lib.js";

const LIB = "vendor/livekit-client-2.24.1.umd.js";
const OPENS_MS = 10 * 60_000; // the call opens 10 minutes before the start
const CLOSES_MS = 60 * 60_000; // and closes 60 minutes after it (calls.py)

// True while a session's call window is open: the server decides, this only shows the button.
export const callOpen = (startAt) => {
  const start = new Date(startAt).getTime();
  return Date.now() >= start - OPENS_MS && Date.now() < start + CLOSES_MS;
};

let room = null;
let closeTimer = 0;

export function leaveCall() {
  clearTimeout(closeTimer);
  if (room) room.disconnect();
  room = null;
}

function loadLib() {
  if (window.LivekitClient) return Promise.resolve(window.LivekitClient);
  return new Promise((resolve, reject) => {
    const script = h("script", { src: LIB });
    script.addEventListener("load", () => resolve(window.LivekitClient));
    script.addEventListener("error", reject);
    document.head.append(script);
  });
}

export async function renderCall(view, bookingId, backHash) {
  leaveCall();
  const call = await api("GET", `/bookings/${encodeURIComponent(bookingId)}/call`);
  const LK = await loadLib();
  const other = call.role === "client" ? "درمانگر" : "مراجع";
  const status = h("p", { class: "muted", role: "status" }, "در حال اتصال…");
  const waiting = h("p", { class: "muted waiting" }, `منتظر ورود ${other}…`);
  const remote = h("div", { class: "video remote", "aria-label": `تصویر ${other}` }, waiting);
  const local = h("div", { class: "video local", "aria-label": "تصویر شما" });
  const helper = h("p", { class: "assistant", hidden: true },
    chip("دستیار یادداشت در جلسه است", "warn"),
    " گفت‌وگو برای خلاصهٔ جلسه نوشته می‌شود و درمانگر خلاصه را بازبینی می‌کند.");
  const unblock = h("button", { class: "btn primary", type: "button", hidden: true }, "پخش صدا");
  const mic = h("button", { class: "btn ghost", type: "button" }, "بی‌صدا کردن");
  const cam = h("button", { class: "btn ghost", type: "button" }, "خاموش کردن دوربین");
  const leave = h("button", { class: "btn danger", type: "button" }, "خروج از جلسه");
  view.replaceChildren(
    h("div", { class: "hero" }, h("h1", {}, "جلسهٔ آنلاین"), status),
    helper, unblock,
    h("div", { class: "stage" }, remote, local),
    h("div", { class: "row" }, mic, cam, leave),
  );

  room = new LK.Room({ adaptiveStream: true, dynacast: true });
  const people = () => [...room.remoteParticipants.values()];
  const refresh = () => {
    helper.hidden = !people().some((p) => p.identity === "assistant");
    waiting.hidden = people().some((p) => p.identity !== "assistant");
  };
  room.on(LK.RoomEvent.TrackSubscribed, (track, _pub, participant) => {
    if (participant.identity === "assistant") return; // it publishes nothing anyway
    const el = track.attach();
    if (track.kind === "video") remote.querySelector("video")?.remove();
    remote.append(el);
  });
  room.on(LK.RoomEvent.TrackUnsubscribed, (track) => track.detach().forEach((el) => el.remove()));
  room.on(LK.RoomEvent.ParticipantConnected, refresh);
  room.on(LK.RoomEvent.ParticipantDisconnected, refresh);
  room.on(LK.RoomEvent.Reconnecting, () => { status.textContent = "اتصال قطع شد، در حال اتصال دوباره…"; });
  room.on(LK.RoomEvent.Reconnected, () => { status.textContent = "متصل"; });
  room.on(LK.RoomEvent.Disconnected, () => { status.textContent = "از جلسه خارج شدید."; });
  room.on(LK.RoomEvent.AudioPlaybackStatusChanged, () => { unblock.hidden = room.canPlaybackAudio; });
  room.on(LK.RoomEvent.LocalTrackPublished, (pub) => {
    if (pub.kind === "video") local.replaceChildren(pub.track.attach());
  });
  unblock.addEventListener("click", () => room.startAudio());

  const wss = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/livekit`;
  await room.connect(wss, call.token);
  status.textContent = "متصل";
  refresh();
  try {
    await room.localParticipant.enableCameraAndMicrophone();
  } catch {
    // No camera, or it was refused: an audio-only session.
    await room.localParticipant.setMicrophoneEnabled(true)
      .catch(() => toast("به میکروفون دسترسی داده نشد. از تنظیمات مرورگر اجازه دهید."));
  }

  mic.addEventListener("click", async () => {
    const on = !room.localParticipant.isMicrophoneEnabled;
    await room.localParticipant.setMicrophoneEnabled(on);
    mic.textContent = on ? "بی‌صدا کردن" : "روشن کردن صدا";
  });
  cam.addEventListener("click", async () => {
    const on = !room.localParticipant.isCameraEnabled;
    await room.localParticipant.setCameraEnabled(on).catch(() => toast("دوربین در دسترس نیست."));
    if (!on) local.replaceChildren();
    cam.textContent = room.localParticipant.isCameraEnabled ? "خاموش کردن دوربین" : "روشن کردن دوربین";
  });
  leave.addEventListener("click", () => { leaveCall(); location.hash = backHash; });
  closeTimer = setTimeout(() => { leaveCall(); status.textContent = "زمان جلسه تمام شد."; },
    new Date(call.closes_at).getTime() - Date.now());
}
