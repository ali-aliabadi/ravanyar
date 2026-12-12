// Sign-in, consents, the account screen and the role-based tabs. Each role's screens live in
// their own module. Never log anything here: phone numbers and tokens are personal data.
import {
  $, api, busy, confirmAction, fa, faDateTime, field, h, message, setSignedOutHandler, store, toast,
} from "./lib.js";
import { accountSessionPanel } from "./account-sessions.js";
import { tabs as adminTabs } from "./admin.js";
import { watchAppointmentReminder } from "./appointment-reminder.js";
import { forgetPlannerReminder, showPlannerReminderOn } from "./planner-reminder.js";
import { leaveCall } from "./call.js";
import { clearDirectorySearch, tabs as clientTabs } from "./client.js";
import { exercisesTab } from "./exercises.js";
import { exploreTab } from "./explore.js";
import { guide, INSTALL_GUIDANCE, introduction } from "./guide.js";
import { journalTab, leaveJournal } from "./journal.js";
import { journalSharesTab, leaveReceivedJournalShares } from "./journal-sharing.js";
import { leaveLearningPackMedia } from "./learning-pack-media.js";
import { plannerTab } from "./planner.js";
import { leaveRecordProfile } from "./record-profile.js";
import { referralsTab } from "./referrals.js";
import { resourceReviewsTab } from "./resource-reviews.js";
import { tabs as therapistTabs } from "./therapist.js";
import { workshopsTab } from "./workshops.js";
import { leaveWorkshopBroadcast } from "./workshop-broadcast.js";
import { forgetWorkshopReminder, showWorkshopReminderOn } from "./workshop-reminder.js";
import { marketplaceTab } from "./marketplace.js";
import { SHOW_POST_MVP, visibleRoute } from "./mvp.js";
import { workplaceAdminTab } from "./workplace-programs.js";

const CONSENT_DOCUMENTS = "/auth/consent-documents";
const UPDATED_DOCUMENTS = "متن‌ها به‌روز شده‌اند. لطفاً نسخهٔ جدید را بررسی و بپذیرید.";

const ROLES = { client: "مراجع", therapist: "درمانگر", admin: "مدیر" };
const ACCOUNT = { id: "account", label: "حساب" };
const accountSessions = accountSessionPanel();
const TABS = {
  client: [...clientTabs, referralsTab, exercisesTab, plannerTab, journalTab, exploreTab, workshopsTab, marketplaceTab, guide],
  therapist: [...therapistTabs, referralsTab, exercisesTab, journalSharesTab, workshopsTab, marketplaceTab, guide],
  admin: [...adminTabs, marketplaceTab, workplaceAdminTab, resourceReviewsTab],
};
const TAB_ICONS = { find: "search", bookings: "calendar", account: "person" };

let phone = "";
let me = null;
let mockStaging = false;
let paymentSandbox = false;
let paymentLive = false;
let paymentLiveVerification = false;
let resendTimer = 0;
let verifyDocuments = [];
let missingDocuments = [];

function show(name) {
  if (name !== "phone") {
    for (const details of $("signin-introductions").querySelectorAll("details[open]")) {
      details.open = false;
      details.querySelector("video")?.pause();
    }
  }
  $("auth-layout").hidden = name !== "phone" && name !== "verify";
  for (const sec of document.querySelectorAll("#app > section, .auth-content > section")) {
    sec.hidden = sec.id !== `screen-${name}`;
  }
  const signedIn = name === "account" || name === "view" || name === "consent";
  $("logout").hidden = !signedIn;
  const trustedContact = $("urgent-help-trusted-contact");
  if (trustedContact) trustedContact.hidden = !signedIn || name === "consent" || me?.role !== "client";
  $("tabs").hidden = !(name === "account" || name === "view");
  const inRoom = ["#bookings/call/", "#slots/call/", "#workshops/live/", "#guide/mentoring-requests/call/"]
    .some((prefix) => location.hash.startsWith(prefix));
  watchAppointmentReminder(name === "view" && !inRoom ? me?.role : null);
  showPlannerReminderOn(name === "view" && me?.role === "client" && !inRoom
    && location.hash.split("/")[0] !== "#planner" && !privatePaymentScreen(location.hash));
  showWorkshopReminderOn(SHOW_POST_MVP && name === "view" && me?.role === "client" && !inRoom
    && !privatePaymentScreen(location.hash) && !location.hash.startsWith("#workshops/payments"));
  toast("");
  const focus = document.querySelector(`#screen-${name} input, #screen-${name} button.primary`);
  if (focus) focus.focus({ preventScroll: true });
}

// Tabs: the role's own screens, then the account screen. The hash remembers the open tab.
function renderTabs() {
  const tabs = [...TABS[me.role] || [], ACCOUNT].filter((tab) => visibleRoute(`#${tab.id}`));
  const want = location.hash.slice(1).split("/")[0];
  const active = tabs.find((t) => t.id === want) || tabs[0];
  // Renderers read location.hash directly. Clear unavailable subroutes before dispatch.
  if (location.hash && (want !== active.id || !visibleRoute(location.hash))) {
    history.replaceState(history.state, "", `#${active.id}`);
  }
  $("tabs").replaceChildren(...tabs.map((t) => h("a", {
    class: t === active ? "tab active" : "tab",
    "aria-current": t === active ? "page" : null,
    href: `#${t.id}`,
  }, TAB_ICONS[t.id] && h("span", { class: `icon icon-${TAB_ICONS[t.id]}`, "aria-hidden": "true" }), t.label)));
  return active;
}

async function route() {
  if (!me) return;
  leaveCall(); // any navigation ends a call; the call screen starts its own again
  leaveWorkshopBroadcast();
  leaveJournal();
  leaveReceivedJournalShares();
  leaveLearningPackMedia();
  leaveRecordProfile();
  const tab = renderTabs();
  const view = $("screen-view");
  if (tab === ACCOUNT) {
    const hash = location.hash;
    view.replaceChildren();
    try {
      if (await renderConsents() && location.hash === hash) show("account");
    } catch (err) {
      if (!me || location.hash !== hash) return;
      if (err.status === 401) return signedOut();
      $("consents").replaceChildren(consentRetry(route));
      show("account");
      toast(message(err));
    }
    return;
  }
  accountSessions.close();
  view.replaceChildren(h("p", { class: "view-state", role: "status" }, "در حال بارگذاری…"));
  show("view");
  try {
    await tab.render(view, { me, mockStaging, paymentSandbox, paymentLive, paymentLiveVerification, rerender: route });
  } catch (err) {
    if (err.status === 401) return signedOut();
    view.replaceChildren(h("section", { class: "card view-state" },
      h("h1", {}, "بارگذاری انجام نشد"),
      h("p", { class: "muted", role: "alert" }, message(err)),
      h("button", { class: "btn ghost", type: "button", onclick: route }, "تلاش دوباره")));
  }
}

function signedOut() {
  clearDirectorySearch();
  accountSessions.close();
  forgetPlannerReminder();
  forgetWorkshopReminder();
  leaveCall();
  leaveWorkshopBroadcast();
  leaveJournal();
  leaveReceivedJournalShares();
  leaveLearningPackMedia();
  leaveRecordProfile();
  $("screen-view").replaceChildren();
  $("consents").replaceChildren();
  $("missing").replaceChildren();
  store.del("token");
  me = null;
  verifyDocuments = [];
  missingDocuments = [];
  show("phone");
}
setSignedOutHandler(signedOut);

function startResendCountdown() {
  clearInterval(resendTimer);
  let left = 60; // RESEND_AFTER in the backend
  const btn = $("resend");
  const label = mockStaging ? "دریافت دوبارهٔ کد" : "ارسال دوباره";
  btn.disabled = true;
  const tick = () => {
    btn.textContent = left > 0 ? `${label} (${fa(left)} ثانیه)` : label;
    if (left-- <= 0) { clearInterval(resendTimer); btn.disabled = false; }
  };
  tick();
  resendTimer = setInterval(tick, 1000);
}

async function sendCode() {
  await api("POST", "/auth/code", { phone });
  $("sent-to").textContent = fa(phone);
  startResendCountdown();
}

async function loadVerifyDocuments() {
  const agree = $("agree");
  verifyDocuments = [];
  agree.checked = false;
  agree.disabled = true;
  verifyDocuments = await api("GET", CONSENT_DOCUMENTS);
  agree.disabled = false;
}

function showCodeHint() {
  const role = new FormData($("verify-form")).get("role");
  $("code-hint").textContent = role === "admin"
    ? "کد مخصوص مدیر آزمایشی برای شمارهٔ"
    : "شش رقم آخر شمارهٔ";
}

async function load() {
  try {
    me = await api("GET", "/me");
    $("me-phone").textContent = fa(me.phone.replace(/^\+98/, "0"));
    $("me-role").textContent = ROLES[me.role] || me.role;
    await route();
  } catch (err) {
    if (err.status === 403 && err.detail === "consent_required") return renderMissing();
    if (err.status === 401) return signedOut();
    show("phone");
    toast(message(err));
  }
}

function docItem(doc, extra) {
  const li = document.createElement("li");
  const meta = document.createElement("div");
  meta.className = "meta";
  const open = document.createElement("button");
  open.className = "link";
  open.type = "button";
  open.textContent = doc.title;
  open.addEventListener("click", () => openDoc(doc));
  meta.append(open);
  li.append(meta, ...extra(meta));
  return li;
}

function appointmentTiming() {
  const path = "/me/appointment-sms-timing";
  const summary = h("summary", {}, "زمان یادآور");
  const select = h("select", {}, h("option", { value: "24" }, "۲۴ ساعت پیش از جلسه"),
    h("option", { value: "2" }, "۲ ساعت پیش از جلسه"));
  const save = h("button", { type: "submit", class: "btn ghost small" }, "ذخیرهٔ زمان");
  const form = h("form", { class: "stack", hidden: true, onsubmit: (event) => {
    event.preventDefault();
    busy(save, async () => {
      await api("PUT", path, { hours: Number(select.value) });
      if (form.isConnected) toast("زمان یادآور ذخیره شد.", true);
    });
  } }, field("ارسال یادآور از", select), save);
  const panel = h("details", {}, summary, form);
  panel.addEventListener("toggle", () => {
    if (!panel.open || !form.hidden) return;
    busy(summary, async () => {
      const { hours } = await api("GET", path);
      if (!panel.isConnected) return;
      select.value = String(hours);
      form.hidden = false;
    });
  });
  return panel;
}

function consentHistory(consents, documents) {
  const time = (stamp) => h("time", { datetime: stamp }, faDateTime(stamp));
  const entries = [...consents].reverse().map((consent) => h("li", {},
    h("div", { class: "meta" },
      h("strong", {}, documents.find((doc) => doc.document === consent.document)?.title ?? consent.document),
      h("small", {}, "نسخهٔ پذیرفته‌شده ", h("code", { dir: "ltr" }, consent.version)),
      h("small", {}, "زمان پذیرش ", time(consent.given_at)),
      consent.withdrawn_at && h("small", {}, "پایان اعتبار ", time(consent.withdrawn_at)))));
  return h("li", {}, h("details", {}, h("summary", {}, "سوابق رضایت‌ها"),
    h("ul", { class: "docs" }, entries)));
}

async function renderConsents() {
  const actor = me;
  const [all, documents] = await Promise.all([api("GET", "/me/consents"), api("GET", CONSENT_DOCUMENTS)]);
  if (!actor || actor !== me) return false;
  const list = $("consents");
  list.replaceChildren();
  for (const doc of documents.filter((item) => item.required)) {
    const active = all.find((c) => c.document === doc.document && c.version === doc.version && !c.withdrawn_at);
    list.append(docItem(doc, (meta) => {
      const when = document.createElement("small");
      when.textContent = active
        ? `پذیرفته‌شده در ${new Date(active.given_at).toLocaleDateString("fa-IR")}`
        : "پذیرش نسخهٔ فعلی لازم است";
      meta.append(when);
      const chip = document.createElement("span");
      chip.className = active ? "chip ok" : "chip off";
      chip.textContent = active ? "فعال" : "غیرفعال";
      if (!active) return [chip];
      const btn = document.createElement("button");
      btn.className = "btn ghost small";
      btn.textContent = "پس گرفتن";
      btn.addEventListener("click", () => withdraw(doc, btn));
      return [chip, btn];
    }));
  }
  const optional = actor.role === "admin" ? [] : documents.filter((item) => !item.required);
  for (const doc of optional) {
    const { document: name, version } = doc;
    if (name === "appointment_sms" && actor.role !== "client") continue;
    const active = all.find((c) => c.document === name && c.version === version && !c.withdrawn_at);
    list.append(docItem(doc, (meta) => {
      const chip = h("span", { class: active ? "chip ok" : "chip off" }, active ? "روشن" : "خاموش");
      const btn = h("button", { class: "btn ghost small", type: "button" }, active ? "خاموش کردن" : "روشن کردن");
      if (name === "appointment_sms" && active) meta.append(appointmentTiming());
      btn.addEventListener("click", () => (active ? withdraw(doc, btn) : busy(btn, async () => {
        if (name === "appointment_sms" && !await confirmAction(doc.title, doc.body, "روشن کردن")) return;
        if (!btn.isConnected) return;
        await api("POST", "/me/consents", { document: name, version });
        await renderConsents();
        toast(`${doc.title} روشن شد.`, true);
      })));
      return [chip, btn];
    }));
  }
  if (all.length) list.append(consentHistory(all, documents));
  return true;
}

function consentRetry(retry) {
  return h("li", {}, h("button", { class: "btn ghost", type: "button", onclick: retry }, "تلاش دوباره"));
}

async function renderMissing() {
  const token = store.get("token");
  const list = $("missing");
  const accept = $("accept-all");
  me = null;
  missingDocuments = [];
  list.replaceChildren();
  accept.hidden = true;
  show("consent");
  try {
    const documents = await api("GET", CONSENT_DOCUMENTS);
    if (store.get("token") !== token) return;
    missingDocuments = documents.filter((doc) => doc.required);
    list.replaceChildren(...missingDocuments.map((doc) => (
      docItem(doc, () => [h("span", { class: "chip" }, "نیاز به تأیید")])
    )));
    accept.hidden = false;
    return true;
  } catch (err) {
    if (store.get("token") !== token) return;
    list.replaceChildren(consentRetry(renderMissing));
    toast(message(err));
  }
}

function openDoc(doc) {
  $("doc-title").textContent = doc.title;
  $("doc-body").textContent = doc.body;
  $("doc-version").textContent = doc.version;
  $("doc-dialog").showModal();
}

async function withdraw(doc, btn) {
  const message = doc.document === "appointment_sms" ? "یادآورهای پیامکی بعدی فرستاده نمی‌شوند."
    : doc.document === "session_ai" ? "دستیار یادداشت دیگر به جلسه‌های شما نمی‌پیوندد و پیش‌نویس‌های تأییدنشده پاک می‌شوند."
    : "تا وقتی دوباره نپذیرید، به حساب خود دسترسی نخواهید داشت.";
  const ok = await confirmAction(
    `پس گرفتن رضایت «${doc.title}»`,
    message,
    "پس گرفتن",
  );
  if (!ok) return;
  await busy(btn, async () => {
    await api("POST", `/me/consents/${doc.document}/withdraw`);
    await load();
  });
}

const privatePaymentScreen = (hash) => /^#bookings\/(checkout|receipts|pending-payments)(?:\/|$)/.test(hash)
  || hash.startsWith("#payment-reviews/appointments/");
const privateCareScreen = (hash) => ["#record", "#notes", "#journal", "#journal-shares",
  "#exercises", "#planner", "#referrals"].includes(hash.split("/")[0])
  || hash.startsWith("#slots/prepare/");

document.addEventListener("DOMContentLoaded", () => {
  $("signin-introductions").replaceChildren(
    introduction("client", "جست‌وجوی درمانگر، رزرو نوبت و ورود به جلسه را ببینید."),
    introduction("therapist", "با ساخت پروفایل، ارسال مدارک و اعلام زمان‌های آزاد آشنا شوید."),
    h("details", { class: "card" }, h("summary", {}, "نصب روان‌یار"), h("p", { class: "muted" }, INSTALL_GUIDANCE)),
  );
  $("account-sessions").append(accountSessions.panel);
  window.addEventListener("pagehide", accountSessions.close);
  window.addEventListener("pagehide", leaveWorkshopBroadcast);
  window.addEventListener("pagehide", leaveJournal);
  window.addEventListener("pagehide", leaveReceivedJournalShares);
  window.addEventListener("pagehide", leaveLearningPackMedia);
  window.addEventListener("pagehide", leaveRecordProfile);
  let clearedCareView = false;
  window.addEventListener("pagehide", () => {
    const hash = location.hash;
    if (privateCareScreen(hash)) {
      const view = $("screen-view");
      view.hidden = true;
      view.replaceChildren();
      me = null;
      clearedCareView = true;
    } else if (hash === "#guide/trusted-contact" || hash.startsWith("#guide/child-centres")
        || hash === "#guide/workplace" || hash === "#workplace"
        || privatePaymentScreen(hash)
        || hash === "#workshops/registrations" || hash.startsWith("#workshops/live/")
        || hash === "#marketplace/cart" || hash.startsWith("#marketplace/orders")
        || hash.startsWith("#marketplace/services")
        || hash.startsWith("#marketplace/learning-packs/reviews")
        || hash.startsWith("#marketplace/learning-packs/purchases")) {
      $("screen-view").replaceChildren();
    }
  });
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    if (clearedCareView || privateCareScreen(location.hash)) {
      clearedCareView = false;
      if (store.get("token")) load();
      else signedOut();
      return;
    }
    const tab = location.hash.split("/")[0];
    if (["#bookings", "#slots"].some((prefix) => location.hash.startsWith(`${prefix}/support/`))
        || location.hash === "#guide/trusted-contact"
        || location.hash.startsWith("#guide/child-centres")
        || location.hash === "#guide/workplace" || tab === "#workplace"
        || privatePaymentScreen(location.hash)
        || location.hash.startsWith("#guide/mentoring-requests/feedback/")
        || location.hash === "#marketplace/cart" || location.hash.startsWith("#marketplace/orders")
        || location.hash.startsWith("#marketplace/services")
        || location.hash.startsWith("#marketplace/learning-packs/reviews")
        || location.hash.startsWith("#marketplace/learning-packs/purchases")
        || tab === "#workshops") route();
  });
  const query = new URLSearchParams(location.search);
  const checkout = query.get("checkout");
  const learning = query.get("learning_checkout");
  const workshop = query.get("workshop_checkout");
  const marketplace = query.get("marketplace_checkout");
  const identity = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
  if (identity.test(learning ?? "")) {
    history.replaceState(null, "", `${location.pathname}#marketplace/learning-packs/purchases/${learning}/return`);
  } else if (identity.test(workshop ?? "")) {
    history.replaceState(null, "", `${location.pathname}#workshops/payments/${workshop}/return`);
  } else if (identity.test(marketplace ?? "")) {
    history.replaceState(null, "", `${location.pathname}#marketplace/orders/payment/${marketplace}/return`);
  } else if (identity.test(checkout ?? "")) {
    history.replaceState(null, "", `${location.pathname}#bookings/checkout/${checkout}`);
  }
  $("urgent-help").addEventListener("click", () => $("urgent-help-dialog").showModal());
  $("urgent-help-trusted-contact")?.addEventListener("click", () => {
    $("urgent-help-dialog").close();
    if (location.hash === "#guide/trusted-contact") document.querySelector("#screen-view h1")?.focus();
  });
  $("phone-form").addEventListener("submit", (e) => {
    e.preventDefault();
    phone = $("phone").value.trim();
    if (!phone) return toast("شمارهٔ موبایل را وارد کنید.");
    busy(e.submitter, async () => {
      await loadVerifyDocuments();
      await sendCode();
      show("verify");
    });
  });

  $("verify-form").addEventListener("submit", (e) => {
    e.preventDefault();
    busy(e.submitter, async () => {
      if (!verifyDocuments.length) await loadVerifyDocuments();
      if (!$("agree").checked) return toast("برای ادامه باید شرایط و حریم خصوصی را بپذیرید.");
      const { version: terms } = verifyDocuments.find((doc) => doc.document === "terms");
      const { version: privacy } = verifyDocuments.find((doc) => doc.document === "privacy");
      try {
        const { token } = await api("POST", "/auth/verify", {
          phone,
          code: $("code").value.trim(),
          role: new FormData(e.target).get("role"),
          terms_version: terms,
          privacy_version: privacy,
        });
        store.set("token", token);
      } catch (err) {
        if (err.detail !== "outdated_version") throw err;
        await loadVerifyDocuments();
        return toast(UPDATED_DOCUMENTS);
      }
      $("code").value = "";
      clearInterval(resendTimer);
      await load();
    });
  });
  $("verify-form").addEventListener("change", (e) => {
    if (mockStaging && e.target.name === "role") showCodeHint();
  });

  $("resend").addEventListener("click", (e) => busy(e.currentTarget, async () => {
    await sendCode();
      toast(mockStaging ? "کد آزمایشی دوباره فعال شد." : "کد جدید ارسال شد.", true);
  }));

  $("change-phone").addEventListener("click", () => { clearInterval(resendTimer); show("phone"); });

  for (const btn of document.querySelectorAll("[data-doc]")) {
    btn.addEventListener("click", () => busy(btn, async () => {
      if (!verifyDocuments.length) await loadVerifyDocuments();
      openDoc(verifyDocuments.find((doc) => doc.document === btn.dataset.doc));
    }));
  }

  $("accept-all").addEventListener("click", (e) => busy(e.currentTarget, async () => {
    const token = store.get("token");
    try {
      for (const { document, version } of missingDocuments) {
        if (store.get("token") !== token) return;
        await api("POST", "/me/consents", { document, version });
      }
    } catch (err) {
      if (err.detail !== "outdated_version") throw err;
      if (store.get("token") === token && await renderMissing()) toast(UPDATED_DOCUMENTS);
      return;
    }
    if (store.get("token") === token) await load();
  }));

  $("logout").addEventListener("click", (e) => busy(e.currentTarget, async () => {
    await api("POST", "/auth/logout").catch(() => null); // signing out locally is what matters
    signedOut();
  }));

  $("logout-others").addEventListener("click", (event) => busy(event.currentTarget, async () => {
    const actor = me;
    const confirmed = await confirmAction("خروج از نشست‌های دیگر",
      "ورودهای دیگر این حساب لغو می‌شوند. همین نشست فعال می‌ماند.", "خروج از نشست‌های دیگر");
    if (!confirmed || !actor || me !== actor) return;
    await api("POST", "/auth/logout-others");
    if (me === actor) {
      toast("ورودهای دیگر این حساب لغو شدند.", true);
      await accountSessions.refresh();
    }
  }));

  $("delete").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    const ok = await confirmAction(
      "حذف همیشگی حساب",
      "همهٔ اطلاعات شما غیرقابل بازیابی می‌شود. مطمئن هستید؟",
      "بله، حذف شود",
    );
    if (!ok) return;
    busy(btn, async () => {
      await api("DELETE", "/me");
      signedOut();
      toast("حساب شما حذف شد.", true);
    });
  });

  api("GET", "/health").then((health) => {
    mockStaging = Boolean(health?.mock_staging);
    paymentSandbox = Boolean(health?.payment_sandbox);
    paymentLive = Boolean(health?.payment_live);
    paymentLiveVerification = Boolean(health?.payment_live_verification);
    $("staging").hidden = !mockStaging && !health?.test_mode;
    $("role-admin").hidden = !health?.test_mode;
    if (mockStaging) {
      $("phone-hint").textContent = "یک شمارهٔ موبایل آزمایشی وارد کنید. کد ورود شش رقم آخر آن است.";
      showCodeHint();
    } else if (health?.test_mode) {
      $("phone-hint").textContent = "از شمارهٔ آزمایشی و کد ثابت محیط آزمایشی استفاده کنید.";
      $("code-hint").textContent = "کد ثابت آزمایشی برای شمارهٔ";
    }
  }).catch(() => null).finally(() => {
    window.addEventListener("hashchange", route);
    if (store.get("token")) load();
    else show("phone");
  });
});
