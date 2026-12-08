import { api, busy, confirmAction, fa, h, sandboxPaymentDestination, toast, toman } from "./lib.js";

function livePaymentDestination(value) {
  const url = new URL(value);
  if (url.origin !== "https://payment.zarinpal.com"
      || !/^\/pg\/StartPay\/A[A-Za-z0-9]{35}$/.test(url.pathname)
      || url.search || url.hash || url.username || url.password) {
    throw new Error("Invalid payment destination");
  }
  return url.href;
}

export async function startAppointmentCheckout(button, profile, slot, live) {
  const title = live ? "پرداخت نوبت با زرین‌پال" : "پرداخت آزمایشی با زرین‌پال";
  const next = live ? "رفتن به درگاه پرداخت" : "رفتن به درگاه آزمایشی";
  const amount = (rial) => rial % 10 === 0 ? toman(rial) : `${fa(rial.toLocaleString("en-US"))} ریال`;
  if (!profile.fee_rial) return toast("هزینهٔ این نوبت برای پرداخت در دسترس نیست.");
  const caption = `هزینهٔ نوبت ${amount(profile.fee_rial)} است.`;
  const confirm = await confirmAction(title, live
    ? `${caption} اگر نوبت ثبت نشود، پشتیبانی می‌تواند پرداخت تأییدشده را با شمارهٔ پیگیری بررسی کند.`
    : `${caption} هیچ پولی جابه‌جا نمی‌شود.`, next);
  if (!confirm || !button.isConnected) return;
  return busy(button, async () => {
    const payload = { slot_id: slot.id };
    if (live) payload.expected_amount = profile.fee_rial;
    const intent = await api("POST", "/bookings/checkouts", payload);
    if (!button.isConnected) return;
    if (intent.amount !== profile.fee_rial) {
      if (live) return toast("هزینهٔ نوبت تغییر کرده است. پروفایل درمانگر را دوباره باز کنید.");
      const accepted = await confirmAction(title,
        `هزینهٔ فعلی ${amount(intent.amount)} است. هیچ پولی جابه‌جا نمی‌شود.`, next);
      if (!accepted || !button.isConnected) return;
    }
    location.assign(live ? livePaymentDestination(intent.payment_url) : sandboxPaymentDestination(intent.payment_url));
  });
}

export async function renderCheckoutResult(view, id, cancelled) {
  const title = h("h1", {}, "نتیجهٔ پرداخت");
  const body = h("section", { class: "card stack" });
  const bookings = () => h("a", { class: "btn ghost", href: "#bookings" }, "نوبت‌های من");
  const retry = (label = "بررسی دوباره") => h("button", { class: "btn primary", type: "button",
    onclick: (event) => busy(event.currentTarget, check) }, label);
  view.replaceChildren(h("div", { class: "hero" }, title), body);
  async function check() {
    const result = await api("POST", `/bookings/checkouts/${encodeURIComponent(id)}/verify`);
    if (!body.isConnected) return;
    const live = result.gateway_mode === "live";
    const payment = live ? "پرداخت" : "پرداخت آزمایشی";
    title.textContent = `نتیجهٔ ${payment}`;
    const label = {
      booked: `${payment} تأیید شد و نوبت رزرو شد.`,
      review: result.reviewed_at ? `${payment} بررسی شد. نوبتی ثبت نشده است.`
        : `${payment} تأیید شد، اما زمان دیگر قابل رزرو نبود. شمارهٔ پیگیری را برای بررسی نگه دارید.`,
      failed: `شروع ${payment} انجام نشد.`,
      pending: new Date(result.expires_at) <= new Date()
        ? "مهلت نگهداری نوبت تمام شده است. اگر در درگاه پرداخت کردید، وضعیت را دوباره بررسی کنید."
        : "هنوز تأیید پرداخت از درگاه دریافت نشده است.",
    }[result.status];
    body.replaceChildren(h("p", { role: "status" }, label),
      result.reference && h("p", {}, "شمارهٔ پیگیری ", h("b", { dir: "ltr" }, fa(result.reference))),
      h("div", { class: "row" }, result.status === "pending" && retry(),
        result.reference && h("a", { class: "btn ghost", href: `#bookings/receipts/${encodeURIComponent(id)}` },
          "باز کردن رسید"),
        h("a", { class: "btn ghost", href: "#bookings/pending-payments" }, "پرداخت‌های در انتظار تأیید"), bookings()));
  }
  if (cancelled) {
    body.replaceChildren(h("p", { role: "status" }, "درگاه پرداخت را تأیید نکرد."),
      h("div", { class: "row" }, retry("بررسی وضعیت پرداخت"), bookings()));
    return;
  }
  body.append(h("p", { role: "status" }, "در حال بررسی پرداخت…"));
  await check();
}
