import { api, busy, chip, confirmAction, faDateTime, field, h } from "./lib.js";
import { product } from "./catalog-product.js";

const PATH = "/me/service-shortlist";
const itemPath = (id) => `${PATH}/${encodeURIComponent(id)}`;
const PROGRESS = { saved: "ذخیره‌شده", contacted: "تماس گرفتم", completed: "پیگیری تمام شد" };

export function saveService(item) {
  const status = h("small", { role: "status" });
  const save = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(save, async () => {
    await api("PUT", itemPath(item.id), { revision: item.provider_listing_revision });
    if (save.isConnected) status.textContent = "در فهرست خصوصی ذخیره شد.";
  }) }, "ذخیره در فهرست خصوصی");
  return h("div", { class: "row" }, save, status);
}

function followUp(entry) {
  const select = h("select", {}, Object.entries(PROGRESS).map(([value, label]) => h("option", { value }, label)));
  select.value = entry.status;
  const money = h("input", { type: "number", min: 0, max: 1000000000000, step: 1, inputmode: "numeric", dir: "ltr" });
  const next = h("input", { type: "date" });
  money.value = entry.plan?.quoted_rial ?? "";
  next.value = entry.plan?.follow_up_on ?? "";
  const status = h("small", { role: "status" });
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ پیگیری");
  const form = h("form", { class: "stack", onsubmit: (event) => {
    event.preventDefault();
    const chosen = select.value;
    busy(save, async () => {
      await api("PUT", `${itemPath(entry.id)}/status`, {
        revision: entry.listing.provider_listing_revision, status: chosen,
        plan: { quoted_rial: money.value === "" ? null : money.valueAsNumber, follow_up_on: next.value || null },
      });
      if (form.isConnected) status.textContent = "پیگیری خصوصی ذخیره شد.";
    });
  } }, field("وضعیت پیگیری شخصی", select, "وضعیت را خودتان پس از تماس یا پیگیری ثبت می‌کنید."),
  field("قیمت اعلام‌شده بیرون از روان‌یار (ریال)", money),
  field("تاریخ پیگیری بعدی", next),
  h("div", { class: "row" }, save, status));
  return form;
}

function sampleReservation(entry, refresh) {
  const path = `${itemPath(entry.id)}/test-reservation`;
  const reservation = entry.demo_reservation;
  const active = reservation?.state === "reserved";
  const label = "ثبت رزرو آزمایشی";
  const cancel = h("button", { class: "btn ghost small", type: "button", onclick: async () => {
    if (!await confirmAction("لغو رزرو آزمایشی", "این رزرو نمونه لغو می‌شود.", "لغو رزرو آزمایشی") || !cancel.isConnected) return;
    await busy(cancel, async () => {
      await api("DELETE", `${path}/${encodeURIComponent(reservation.id)}`);
      if (cancel.isConnected) await refresh();
    });
  } }, "لغو رزرو آزمایشی");
  const times = h("select", {}, entry.demo_slots.map((time) => h("option", { value: time }, faDateTime(time))));
  const save = h("button", { class: "btn ghost small", type: "submit" }, label);
  const form = h("form", { class: "stack", onsubmit: async (event) => {
    event.preventDefault();
    const starts_at = times.value;
    if (!await confirmAction(label, `زمان نمونهٔ ${faDateTime(starts_at)} ثبت شود؟ این ثبت به ارائه‌دهنده ارسال نمی‌شود و هزینه‌ای ندارد.`, label) || !save.isConnected) return;
    await busy(save, async () => {
      await api("PUT", path, { revision: entry.listing.provider_listing_revision, starts_at });
      if (save.isConnected) await refresh();
    });
  } }, field("انتخاب زمان نمونه", times), h("div", {}, save));
  return h("section", { class: "stack" }, h("h3", {}, "رزرو آزمایشی خدمت"),
    h("p", { class: "muted" }, "زمان‌های نمونه برای نمایش روند رزرو هستند. رزرو واقعی از مسیر عمومی ارائه‌دهنده پیگیری می‌شود."),
    reservation && h("div", { class: "row" }, chip(active ? "آزمایشی · تأیید شد" : "آزمایشی · لغو شد", active ? "ok" : "off"),
      h("time", { datetime: reservation.starts_at }, faDateTime(reservation.starts_at))),
    active ? h("div", {}, cancel) : form);
}

export async function renderServiceShortlist(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  let latest = 0;
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "خدمات ذخیره‌شده"),
    h("a", { class: "btn ghost small", href: "#marketplace/services" }, "بازگشت به خدمات")), list);

  function card(entry) {
    const remove = h("button", { class: "btn ghost small", type: "button", onclick: () => busy(remove, async () => {
      await api("DELETE", itemPath(entry.id));
      if (list.isConnected) await refresh();
    }) }, "حذف از فهرست");
    return entry.listing ? product(entry.listing, h("div", { class: "stack" }, followUp(entry),
      entry.demo_slots?.length && sampleReservation(entry, refresh), h("div", {}, remove)))
      : h("article", { class: "card stack" },
      h("p", {}, "این معرفی تغییر کرده یا از فهرست برداشته شده است."),
      h("div", {}, remove));
  }

  async function refresh() {
    const request = ++latest;
    const entries = await api("GET", PATH);
    if (request !== latest || !list.isConnected) return;
    list.replaceChildren(...entries.map(card));
    if (!entries.length) list.append(h("p", { class: "card" }, "هنوز خدمتی ذخیره نکرده‌اید."));
  }
  await refresh();
}
