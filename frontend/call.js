// SPEC-0005: a booked session's call, on our own LiveKit server. The LiveKit client is
// vendored (ADR 0007) and loaded only here. Nothing about the call is logged or stored.
import { api, busy, chip, h, toast } from "./lib.js";

const LIB = "vendor/livekit-client-2.24.1.umd.js";
const OPENS_MS = 10 * 60_000; // the call opens 10 minutes before the start
const CLOSES_MS = 60 * 60_000; // and closes 60 minutes after it (calls.py)

// True while a session's call window is open: the server decides, this only shows the button.
export const callOpen = (startAt) => {
  const start = new Date(startAt).getTime();
  return Date.now() >= start - OPENS_MS && Date.now() < start + CLOSES_MS;
};

let activeRoom = null;
let callAttempt = null;
let closeTimer = 0;

export function leaveCall() {
  callAttempt?.abort();
  callAttempt = null;
  clearTimeout(closeTimer);
  activeRoom?.disconnect();
  activeRoom = null;
}

export function loadMediaClient() {
  if (window.LivekitClient) return Promise.resolve(window.LivekitClient);
  return new Promise((resolve, reject) => {
    const script = h("script", { src: LIB });
    script.addEventListener("load", () => resolve(window.LivekitClient));
    script.addEventListener("error", reject);
    document.head.append(script);
  });
}

function deviceCheck(kind, label, signal) {
  const result = h("small", { class: "muted", role: "status" });
  const button = h("button", { class: "btn ghost", type: "button" }, `تست ${label}`);
  button.addEventListener("click", async () => {
    button.disabled = true;
    result.textContent = "در حال بررسی دسترسی…";
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ [kind]: true });
      stream.getTracks().forEach((track) => track.stop());
      if (!signal.aborted) result.textContent = `دسترسی به ${label} برقرار شد.`;
    } catch {
      if (!signal.aborted) result.textContent = `دسترسی به ${label} ممکن نشد. اجازهٔ مرورگر و اتصال دستگاه را بررسی کنید.`;
    } finally {
      button.disabled = false;
    }
  });
  return h("div", {}, button, result);
}

function sessionConsent(bookingId, signal) {
  const path = `/bookings/${encodeURIComponent(bookingId)}/ai-consent`;
  const summary = h("summary", {}, "خلاصهٔ هوشمند این جلسه (اختیاری)");
  const status = h("p", { class: "muted", role: "status" }, "در حال بررسی رضایت…");
  const change = h("button", { class: "btn ghost small", type: "button", hidden: true });
  let state;
  function show(next) {
    if (signal.aborted) return;
    state = next;
    summary.textContent = next.active ? "خلاصهٔ هوشمند این جلسه (رضایت ثبت شد)" : "خلاصهٔ هوشمند این جلسه (اختیاری)";
    status.textContent = next.active ? "رضایت شما برای همین جلسه ثبت شده است."
      : next.can_enable ? "هنوز رضایت نداده‌اید." : "این گزینه اکنون برای این جلسه در دسترس نیست.";
    change.textContent = next.active ? "پس گرفتن رضایت این جلسه" : "رضایت برای همین جلسه";
    change.hidden = !next.active && !next.can_enable;
  }
  change.addEventListener("click", () => busy(change, async () => {
    const next = await api("PUT", path, { enabled: !state.active, version: state.version });
    show(next);
  }));
  api("GET", path).then(show).catch(() => {
    if (!signal.aborted) status.textContent = "وضعیت رضایت بارگذاری نشد. همچنان می‌توانید وارد جلسه شوید.";
  });
  return h("details", { class: "card" }, summary,
    h("p", {}, "این گزینه فقط برای جلسه‌های آزمایشی است. اگر هر دو نفر رضایت بدهید، صدای جلسه برای تبدیل به متن و ساخت پیش‌نویس خلاصه " +
      "به Gemini شرکت Google فرستاده می‌شود. درمانگر پیش‌نویس را بازبینی می‌کند. می‌توانید رضایت را در همین جلسه پس بگیرید."),
    status, change);
}

export function renderCall(view, identity, backHash, { academic = false } = {}) {
  leaveCall();
  callAttempt = new AbortController();
  const { signal } = callAttempt;
  const consent = academic ? null : sessionConsent(identity, signal);
  const route = academic ? "/mentoring-requests" : "/bookings";
  const title = h("h1", { tabindex: -1 }, academic ? "آمادگی برای جلسهٔ آموزشی" : "آمادگی برای جلسهٔ آنلاین");
  const microphone = h("input", { type: "checkbox", checked: true });
  const camera = h("input", { type: "checkbox", checked: true });
  const join = h("button", { class: "btn primary", type: "button" }, "ورود به جلسه");
  join.addEventListener("click", () => busy(join, async () => {
    const devices = { audio: microphone.checked, video: camera.checked };
    try {
      const call = await api("GET", `${route}/${encodeURIComponent(identity)}/call`);
      if (!signal.aborted) await connectCall(view, call, backHash, consent, signal, devices);
    } catch (error) {
      if (!signal.aborted) throw error;
    }
  }));
  view.replaceChildren(
    h("div", { class: "hero" }, title),
    h("section", { class: "card stack" },
      h("p", { class: "muted" },
        "می‌توانید پیش از ورود، دسترسی دوربین و میکروفون را بررسی کنید. این بررسی اختیاری است و صدا یا تصویر ارسال نمی‌شود."),
      h("div", { class: "stack" }, deviceCheck("video", "دوربین", signal), deviceCheck("audio", "میکروفون", signal)),
      h("div", { class: "checks" }, h("label", {}, microphone, "ورود با میکروفون روشن"),
        h("label", {}, camera, "ورود با دوربین روشن")),
      h("div", { class: "row" }, join, h("a", { class: "btn ghost", href: `#${backHash}` }, "بازگشت"))),
    consent,
  );
  title.focus({ preventScroll: true });
}

async function connectCall(view, call, backHash, consent, signal, devices) {
  const LK = await loadMediaClient();
  if (signal.aborted) return;
  const other = { client: "درمانگر", therapist: "مراجع", learner: "راهنما", mentor: "یادگیرنده" }[call.role];
  const title = h("h1", { tabindex: -1 }, consent ? "جلسهٔ آنلاین" : "جلسهٔ آموزشی آنلاین");
  const status = h("p", { class: "muted", role: "status" }, "متصل");
  const waiting = h("p", { class: "muted waiting" }, `منتظر ورود ${other}…`);
  const remote = h("div", { class: "video remote", "aria-label": `تصویر ${other}` }, waiting);
  const local = h("div", { class: "video local", "aria-label": "تصویر شما", hidden: true });
  const helper = consent && h("p", { class: "assistant", hidden: true },
    chip("دستیار یادداشت در جلسه است", "warn"),
    " گفت‌وگو برای خلاصهٔ جلسه نوشته می‌شود و درمانگر خلاصه را بازبینی می‌کند.");
  const unblock = h("button", { class: "btn primary", type: "button", hidden: true }, "پخش صدا");
  const mic = h("button", { class: "btn ghost", type: "button", disabled: true }, "روشن کردن صدا");
  const cam = h("button", { class: "btn ghost", type: "button", disabled: true }, "روشن کردن دوربین");
  const leave = h("button", { class: "btn danger", type: "button" }, "خروج از جلسه");
  const room = new LK.Room({ adaptiveStream: true, dynacast: true });
  const publisher = room.localParticipant;
  activeRoom = room;
  const people = () => [...room.remoteParticipants.values()];
  const refresh = () => {
    if (helper) helper.hidden = !people().some((p) => p.identity === "assistant");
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
  room.on(LK.RoomEvent.Disconnected, () => {
    if (!signal.aborted) status.textContent = "از جلسه خارج شدید.";
  });
  room.on(LK.RoomEvent.AudioPlaybackStatusChanged, () => { unblock.hidden = room.canPlaybackAudio; });
  room.on(LK.RoomEvent.LocalTrackPublished, (pub) => {
    if (pub.kind === "video") local.replaceChildren(pub.track.attach());
  });
  unblock.addEventListener("click", () => room.startAudio());

  const wss = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/livekit`;
  try {
    await room.connect(wss, call.token);
  } catch (error) {
    if (activeRoom === room) activeRoom = null;
    await room.disconnect();
    throw error;
  }
  if (signal.aborted) {
    await room.disconnect();
    return;
  }
  view.replaceChildren(
    h("div", { class: "hero" }, title, status),
    helper, unblock,
    consent,
    h("div", { class: "stage" }, remote, local),
    h("div", { class: "row" }, mic, cam, leave),
  );
  title.focus({ preventScroll: true });
  refresh();
  leave.addEventListener("click", () => { leaveCall(); location.hash = backHash; });
  closeTimer = setTimeout(() => { leaveCall(); status.textContent = "زمان جلسه تمام شد."; },
    new Date(call.closes_at).getTime() - Date.now());
  function showDevices() {
    mic.textContent = publisher.isMicrophoneEnabled ? "بی‌صدا کردن" : "روشن کردن صدا";
    cam.textContent = publisher.isCameraEnabled ? "خاموش کردن دوربین" : "روشن کردن دوربین";
    local.hidden = !publisher.isCameraEnabled;
  }
  async function setMicrophone(enabled) {
    await publisher.setMicrophoneEnabled(enabled).catch(() => {
      if (!signal.aborted) toast("به میکروفون دسترسی داده نشد. از تنظیمات مرورگر اجازه دهید.");
    });
    if (!signal.aborted) showDevices();
  }
  async function setCamera(enabled) {
    await publisher.setCameraEnabled(enabled).catch(() => {
      if (!signal.aborted) toast("دوربین در دسترس نیست.");
    });
    if (!signal.aborted) showDevices();
  }
  mic.addEventListener("click", () => busy(mic, () => setMicrophone(!publisher.isMicrophoneEnabled)));
  cam.addEventListener("click", () => busy(cam, () => setCamera(!publisher.isCameraEnabled)));
  if (devices.audio && devices.video) {
    try {
      await publisher.enableCameraAndMicrophone();
    } catch {
      if (!signal.aborted) await setMicrophone(true);
    }
  } else if (devices.audio) await setMicrophone(true);
  else if (devices.video) await setCamera(true);
  if (signal.aborted) return;
  showDevices();
  mic.disabled = false;
  cam.disabled = false;
}
