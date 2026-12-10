import { api, busy, confirmAction, faDateTime, field, h, toast } from "./lib.js";

const RECEIVED = "/therapist/journal-shares";
const PAGE_SIZE = 20;
const DURATIONS = [["1", "۱ روز"], ["7", "۷ روز"], ["30", "۳۰ روز"], ["", "تا زمان پس گرفتن دسترسی"]];
const sessionLabel = (recipient) =>
  [recipient.therapist, faDateTime(recipient.start_at)].filter(Boolean).join("، ");
const expiryLabel = (value) => value && h("small", { class: "muted" },
  "پایان دسترسی در ", h("time", { datetime: value }, faDateTime(value)));

export function journalShareButton(entryPath, revision, { voice = false } = {}) {
  const path = `${entryPath}/share`;
  const mount = h("div", { class: "stack" });
  const open = h("button", { class: "btn ghost small", type: "button" },
    voice ? "اشتراک‌گذاری صدا با درمانگر" : "اشتراک‌گذاری با درمانگر");
  open.addEventListener("click", () => busy(open, showState));
  mount.append(h("div", {}, open));

  async function showState() {
    const state = await api("GET", path);
    if (!mount.isConnected) return;
    if (state.active) {
      const { id, recipient, expires_at } = state.active;
      const withdraw = h("button", { class: "btn ghost small", type: "button" }, "پس گرفتن دسترسی");
      withdraw.addEventListener("click", () => busy(withdraw, async () => {
        await api("DELETE", `${path}/${encodeURIComponent(id)}`);
        if (mount.isConnected) await showState();
      }));
      const description = voice ? "این ضبط صوتی" : "این یادداشت";
      mount.replaceChildren(h("p", { class: "muted" },
        `${description} با درمانگر این جلسه به اشتراک گذاشته شده است: ${sessionLabel(recipient)}`),
      expiryLabel(expires_at), h("div", {}, withdraw));
      return;
    }
    if (!state.choices.length) {
      mount.replaceChildren(h("p", { class: "muted" },
        "برای اشتراک یادداشت، باید یک جلسهٔ پایان‌یافته با درمانگر تأییدشده داشته باشید."));
      return;
    }
    const select = h("select", {}, h("option", { value: "" }, "انتخاب کنید"),
      state.choices.map((recipient) =>
        h("option", { value: recipient.booking_id }, sessionLabel(recipient))));
    const durations = voice ? DURATIONS.filter(([value]) => value) : DURATIONS;
    const duration = h("select", {}, durations.map(([value, label]) =>
      h("option", { value, selected: value === (voice ? "1" : "7") }, label)));
    const share = h("button", { class: "btn primary small", type: "button", disabled: true }, "ادامه");
    select.addEventListener("change", () => { share.disabled = !select.value; });
    share.addEventListener("click", async () => {
      const recipient = state.choices.find((item) => item.booking_id === select.value);
      if (!recipient) return;
      const days = duration.value ? Number(duration.value) : null;
      const term = days === null ? duration.selectedOptions[0].textContent
        : `به مدت ${duration.selectedOptions[0].textContent}`;
      const content = voice
        ? "صدای همین یادداشت را در روان‌یار پخش کند. متن و دستهٔ خصوصی همراه آن ارسال نمی‌شوند."
        : "متن همین یادداشت را در روان‌یار باز کند.";
      const withdrawal = voice
        ? "پس گرفتن دسترسی، نسخه‌هایی را که درمانگر قبلاً دریافت کرده حذف نمی‌کند."
        : "هر زمان می‌توانید دسترسی آینده را پس بگیرید.";
      const ok = await confirmAction(voice ? "اشتراک همین ضبط صوتی" : "اشتراک همین یادداشت",
        `با تأیید شما، ${recipient.therapist || "درمانگر انتخاب‌شده"} می‌تواند ${term} ${content} ${withdrawal} اگر به پاسخ فوری نیاز دارید، از گزینهٔ کمک فوری استفاده کنید.`,
        "اشتراک‌گذاری");
      if (!ok || !mount.isConnected) return;
      await busy(share, async () => {
        try {
          await api("POST", path, {
            booking_id: recipient.booking_id, version: state.version, duration_days: days, revision,
          });
        } catch (error) {
          if (error.status !== 409) throw error;
          if (mount.isConnected) toast("یادداشت را دوباره باز کنید و متن و وضعیت اشتراک را بررسی کنید.");
          return;
        }
        if (mount.isConnected) await showState();
      });
    });
    mount.replaceChildren(field("درمانگر و جلسهٔ پایان‌یافته", select),
      field("مدت دسترسی", duration), h("div", {}, share));
  }
  return mount;
}

let closeReceived;

export function leaveReceivedJournalShares() {
  closeReceived?.();
  closeReceived = undefined;
}

async function renderReceived(view) {
  const panel = h("section", { class: "card stack" });
  const detail = h("div", { hidden: true });
  const list = h("div", { class: "stack" });
  panel.append(list, detail);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "یادداشت‌های دریافتی")), panel);
  let loading = 0;
  let selection = 0;
  let playbackUrl;
  closeReceived = close;

  function close() {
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

  async function showPage(page) {
    const request = ++loading;
    close();
    const { items, count } = await api("GET", `${RECEIVED}?page=${page}`);
    if (!panel.isConnected || request !== loading) return;
    if (!items.length && page > 1) return showPage(page - 1);
    const entries = items.map((item) => {
      const label = `جلسهٔ ${faDateTime(item.appointment_at)}`;
      const open = h("button", { class: "btn ghost small", type: "button" }, "باز کردن");
      open.addEventListener("click", () => busy(open, async () => {
        close();
        const selected = selection;
        const path = `${RECEIVED}/${encodeURIComponent(item.id)}`;
        const content = item.audio
          ? await api("GET", `${path}/audio`, undefined, { raw: true }).then((response) => response.blob())
          : (await api("GET", path)).body;
        if (!panel.isConnected || selected !== selection) return;
        let media;
        if (item.audio) {
          playbackUrl = URL.createObjectURL(content);
          media = h("audio", { class: "journal-audio", controls: true, src: playbackUrl, "aria-label": "یادداشت صوتی دریافتی" });
        } else {
          media = h("p", { dir: "auto" }, content);
        }
        detail.replaceChildren(h("article", { class: "note stack" },
          h("h2", {}, label), media,
          h("div", {}, h("button", { class: "btn ghost small", type: "button", onclick: close }, "بستن"))));
        detail.hidden = false;
      }));
      return h("li", {}, h("div", { class: "meta" }, h("span", {}, label),
        h("small", {}, `${item.audio ? "ثبت ضبط صوتی" : "ثبت یادداشت"}: ${faDateTime(item.entry_at)}`), expiryLabel(item.expires_at)), open);
    });
    const nav = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => showPage(target)) }, label);
    list.replaceChildren(entries.length ? h("ul", { class: "docs" }, entries)
      : h("p", { class: "muted" }, "هنوز یادداشتی با شما به اشتراک گذاشته نشده است."),
    h("div", { class: "row" }, page > 1 && nav(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && nav(page + 1, "صفحهٔ بعد")));
  }
  await showPage(1);
}

export const journalSharesTab = { id: "journal-shares", label: "یادداشت‌های دریافتی", render: renderReceived };
