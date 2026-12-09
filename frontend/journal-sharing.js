import { api, busy, confirmAction, faDateTime, field, h, toast } from "./lib.js";

const RECEIVED = "/therapist/journal-shares";
const PAGE_SIZE = 20;
const DURATIONS = [["1", "۱ روز"], ["7", "۷ روز"], ["30", "۳۰ روز"], ["", "تا زمان پس گرفتن دسترسی"]];
const sessionLabel = (recipient) =>
  [recipient.therapist, faDateTime(recipient.start_at)].filter(Boolean).join("، ");
const expiryLabel = (value) => value && h("small", { class: "muted" },
  "پایان دسترسی در ", h("time", { datetime: value }, faDateTime(value)));

export function journalShareButton(entryPath, revision) {
  const path = `${entryPath}/share`;
  const mount = h("div", { class: "stack" });
  const open = h("button", { class: "btn ghost small", type: "button" }, "اشتراک‌گذاری با درمانگر");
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
      mount.replaceChildren(h("p", { class: "muted" },
        `این یادداشت با درمانگر این جلسه به اشتراک گذاشته شده است: ${sessionLabel(recipient)}`),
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
    const duration = h("select", {}, DURATIONS.map(([value, label]) =>
      h("option", { value, selected: value === "7" }, label)));
    const share = h("button", { class: "btn primary small", type: "button", disabled: true }, "ادامه");
    select.addEventListener("change", () => { share.disabled = !select.value; });
    share.addEventListener("click", async () => {
      const recipient = state.choices.find((item) => item.booking_id === select.value);
      if (!recipient) return;
      const days = duration.value ? Number(duration.value) : null;
      const term = days === null ? duration.selectedOptions[0].textContent
        : `به مدت ${duration.selectedOptions[0].textContent}`;
      const ok = await confirmAction("اشتراک همین یادداشت",
        `با تأیید شما، ${recipient.therapist || "درمانگر انتخاب‌شده"} می‌تواند ${term} متن همین یادداشت را در روان‌یار باز کند. هر زمان می‌توانید دسترسی آینده را پس بگیرید. اگر به پاسخ فوری نیاز دارید، از گزینهٔ کمک فوری استفاده کنید.`,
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

async function renderReceived(view) {
  const panel = h("section", { class: "card stack" });
  const detail = h("div", { hidden: true });
  const list = h("div", { class: "stack" });
  panel.append(list, detail);
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "یادداشت‌های دریافتی")), panel);
  let loading = 0;
  let selection = 0;

  function close() {
    selection++;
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
        const { body } = await api("GET", `${RECEIVED}/${encodeURIComponent(item.id)}`);
        if (!panel.isConnected || selected !== selection) return;
        detail.replaceChildren(h("article", { class: "note stack" },
          h("h2", {}, label), h("p", { dir: "auto" }, body),
          h("div", {}, h("button", { class: "btn ghost small", type: "button", onclick: close }, "بستن"))));
        detail.hidden = false;
      }));
      return h("li", {}, h("div", { class: "meta" }, h("span", {}, label),
        h("small", {}, `ثبت یادداشت: ${faDateTime(item.entry_at)}`), expiryLabel(item.expires_at)), open);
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
