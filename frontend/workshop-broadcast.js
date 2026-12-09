import { loadMediaClient } from "./call.js";
import { api, busy, confirmAction, h, toast } from "./lib.js";
import { workshopRunning } from "./workshop-attendance.js";

const NOTICE = "/therapist/workshops/broadcast/notice";
let current = null;

export function leaveWorkshopBroadcast() {
  const session = current;
  if (!session) return;
  current = null;
  session.abort.abort();
  clearTimeout(session.timer);
  session.room?.disconnect().catch(() => {});
}

export function workshopBroadcastLink(item, organizer = false) {
  if (item.delivery === "in_person" || !workshopRunning(item)) return null;
  const id = encodeURIComponent(item.workshop_id ?? item.id);
  return h("a", { class: "btn ghost small", href: `#workshops/live/${id}` },
    organizer ? "کلاس آنلاین" : "تماشای پخش زنده");
}

export function renderWorkshopBroadcast(view, identity, organizer) {
  const session = { abort: new AbortController(), room: null, timer: 0 };
  current = session;
  const { signal } = session.abort;
  const id = encodeURIComponent(identity);
  const path = organizer ? `/therapist/workshops/${id}/broadcast` : `/workshops/${id}/watch`;
  const title = h("h1", { tabindex: -1 }, organizer ? "کلاس آنلاین کارگاه" : "پخش زندهٔ کارگاه");
  const status = h("p", { class: "muted", role: "status" });
  const placeholder = h("p", { class: "waiting" }, organizer ? "دوربین خاموش است." : "منتظر تصویر برگزارکننده…");
  const media = h("div", { class: "video remote workshop-video", hidden: true }, placeholder);
  const join = h("button", { class: "btn primary", type: "button" }, organizer ? "شروع پخش" : "تماشای پخش");
  const mic = h("button", { class: "btn ghost", type: "button", "aria-pressed": "false" }, "میکروفون");
  const cam = h("button", { class: "btn ghost", type: "button", "aria-pressed": "false" }, "دوربین");
  const devices = h("div", { class: "row workshop-media-controls", hidden: true }, mic, cam);
  const playback = h("button", { class: "btn ghost", type: "button", hidden: true }, "پخش صدا");
  const end = h("button", { class: "btn danger", type: "button", hidden: true }, "پایان پخش برای همه");
  const back = h("a", { class: "btn ghost", href: organizer ? "#workshops" : "#workshops/registrations" }, "بازگشت");
  view.replaceChildren(h("div", { class: "hero" }, title), h("section", { class: "card stack" },
    status, media, organizer && devices,
    h("div", { class: "row" }, join, playback, organizer && end, back)));
  title.focus({ preventScroll: true });

  function reset(text, finished = false) {
    const room = session.room;
    session.room = null;
    clearTimeout(session.timer);
    room?.disconnect().catch(() => {});
    media.replaceChildren(placeholder);
    media.hidden = true;
    placeholder.hidden = false;
    devices.hidden = true;
    playback.hidden = true;
    join.hidden = finished;
    if (finished) end.hidden = true;
    mic.setAttribute("aria-pressed", "false");
    cam.setAttribute("aria-pressed", "false");
    status.textContent = text;
  }

  join.addEventListener("click", () => busy(join, async () => {
    let body;
    if (organizer) {
      const { version, text } = await api("GET", NOTICE);
      if (signal.aborted || !await confirmAction("پخش زندهٔ کارگاه", text, "پذیرش و شروع پخش")
          || signal.aborted) return;
      body = { version };
    }
    status.textContent = "در حال اتصال…";
    end.disabled = true;
    try {
      const LK = await loadMediaClient();
      if (signal.aborted) return;
      const grant = await api("POST", path, body);
      if (signal.aborted) return;
      if (organizer) end.hidden = false;
      const room = new LK.Room({ adaptiveStream: true, dynacast: true });
      session.room = room;
      function showVideo() {
        const video = media.querySelector("video");
        if (video) video.hidden = !video.srcObject?.getVideoTracks().some((track) => track.enabled);
        placeholder.hidden = Boolean(video && !video.hidden);
      }
      function attach(track) {
        if (signal.aborted || session.room !== room) return;
        media.append(track.attach());
        showVideo();
      }
      function detach(track) {
        track?.detach().forEach((el) => el.remove());
        if (!media.querySelector("video")) placeholder.hidden = false;
      }
      room.on(LK.RoomEvent.TrackSubscribed, (track, _publication, participant) => {
        if (!organizer && participant.identity === "organizer") attach(track);
      });
      room.on(LK.RoomEvent.TrackUnsubscribed, detach);
      room.on(LK.RoomEvent.LocalTrackPublished, (pub) => {
        if (pub.kind === "video") attach(pub.track);
      });
      room.on(LK.RoomEvent.LocalTrackUnpublished, (pub) => detach(pub.track));
      for (const [event, muted] of [[LK.RoomEvent.TrackMuted, true], [LK.RoomEvent.TrackUnmuted, false]]) {
        room.on(event, (pub) => {
          if (pub.kind !== "video") return;
          const video = media.querySelector("video");
          if (video) video.hidden = muted;
          placeholder.hidden = Boolean(video && !muted);
        });
      }
      room.on(LK.RoomEvent.AudioPlaybackStatusChanged, () => { playback.hidden = room.canPlaybackAudio; });
      room.on(LK.RoomEvent.Reconnecting, () => { status.textContent = "در حال اتصال دوباره…"; });
      room.on(LK.RoomEvent.Reconnected, () => { status.textContent = "متصل"; });
      room.on(LK.RoomEvent.Disconnected, (reason) => {
        if (signal.aborted || session.room !== room) return;
        const ended = reason === LK.DisconnectReason.ROOM_DELETED;
        reset(ended ? "پخش زنده پایان یافت." : "اتصال قطع شد. می‌توانید دوباره وارد شوید.");
      });
      const scheme = location.protocol === "https:" ? "wss" : "ws";
      await room.connect(`${scheme}://${location.host}/livekit`, grant.token);
      if (signal.aborted || session.room !== room) {
        await room.disconnect();
        return;
      }
      join.hidden = true;
      media.hidden = false;
      devices.hidden = !organizer;
      status.textContent = "متصل";
      session.timer = setTimeout(() => reset("زمان کارگاه پایان یافت.", true),
        Math.max(0, Date.parse(grant.closes_at) - Date.now()));
    } catch (error) {
      if (signal.aborted) return;
      reset(error.status === 409 ? "پخش هنوز شروع نشده یا پایان یافته است."
        : "اتصال به پخش ممکن نشد. دوباره تلاش کنید.");
      if (error.status === 401) throw error;
    } finally {
      end.disabled = false;
    }
  }));

  function toggle(button, kind) {
    button.addEventListener("click", () => busy(button, async () => {
      const room = session.room;
      if (!room) return;
      const participant = room.localParticipant;
      const enabled = button.getAttribute("aria-pressed") !== "true";
      try {
        if (kind === "camera") await participant.setCameraEnabled(enabled);
        else await participant.setMicrophoneEnabled(enabled);
      } catch {
        if (!signal.aborted) toast("دسترسی به دستگاه ممکن نشد. اجازهٔ مرورگر را بررسی کنید.");
        return;
      }
      if (session.room === room && !signal.aborted) {
        button.setAttribute("aria-pressed", String(enabled));
      }
    }));
  }
  toggle(mic, "microphone");
  toggle(cam, "camera");
  playback.addEventListener("click", () => busy(playback, () => session.room?.startAudio()));
  end.addEventListener("click", () => busy(end, async () => {
    if (!await confirmAction("پایان پخش", "پخش زنده برای همهٔ شرکت‌کنندگان بسته می‌شود.", "پایان پخش")
        || signal.aborted) return;
    await busy(join, async () => {
      await api("DELETE", path);
      if (!signal.aborted) reset("پخش زنده پایان یافت.", true);
    });
  }));
}
