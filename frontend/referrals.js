import { SPECIALTIES, api, busy, chip, confirmAction, fa, faDateTime, field, h, specialtyNames } from "./lib.js";
import { writtenOpinion } from "./written-opinion.js";

const PATH = "/me/referrals";
const PAGE_SIZE = 20;
const states = {
  proposed: ["در انتظار رضایت مراجع", "warn"],
  shared: ["به اشتراک گذاشته شده", "ok"],
  closed: ["بسته شده", "off"],
  declined: ["گیرنده نپذیرفت", "off"],
};
function statusChip(item) {
  if (item.status === "shared" && item.review_completed_at) return chip("بررسی انجام شد", "ok");
  if (item.status === "shared" && item.accepted_at) return chip("پذیرفته‌شده برای بررسی", "ok");
  return chip(...states[item.status]);
}
const listLink = () => h("a", { class: "btn ghost small", href: "#referrals" }, "فهرست ارجاع‌ها");

async function renderProposal(panel, ownId, submit, excluded = null) {
  const query = h("input", { type: "search", maxlength: 100 });
  const consultation = h("textarea", { rows: 3, maxlength: 600, dir: "auto" });
  const specialty = h("select", {}, h("option", { value: "" }, "همهٔ تخصص‌ها"),
    Object.entries(SPECIALTIES).map(([value, name]) => h("option", { value }, name)));
  const availability = h("input", { type: "checkbox", name: "available_soon" });
  const search = h("button", { class: "btn primary small", type: "submit" }, "جست‌وجوی درمانگر");
  const results = h("div", { class: "stack", "aria-live": "polite" });
  const form = h("form", { class: "stack" }, field("نام یا عنوان درمانگر", query),
    field("تخصص", specialty), h("label", { class: "check" }, availability, "زمان آزاد در ۷ روز آینده"),
    field("پرسش برای نظر دوم (اختیاری)", consultation,
      "برای پرسش‌های غیر فوری. مراجع قبل از اشتراک، متن پرسش را می‌بیند."),
    h("div", { class: "row" }, search, listLink()));
  panel.replaceChildren(h("h2", {}, excluded ? "انتخاب متخصص جایگزین" : "انتخاب درمانگر برای ارجاع"),
    h("p", { class: "muted" }, "مراجع خلاصه و نام گیرنده را پیش از دادن رضایت می‌بیند."), form, results);
  let filter = { q: "", specialty: null, available_soon: false };
  let latest = 0;

  async function lookup(page) {
    const request = ++latest;
    const { items, count } = await api("POST", `/therapists/search?page=${page}`, filter);
    if (!panel.isConnected || request !== latest) return;
    const rows = items.filter((item) => item.id !== ownId && item.id !== excluded).map((item) => {
      const propose = h("button", { class: "btn ghost small", type: "button" }, "پیشنهاد ارجاع");
      propose.addEventListener("click", async () => {
        const question = consultation.value.trim() || null;
        const contents = question ? "خلاصه و پرسش نظر دوم" : "خلاصه";
        const accepted = await confirmAction("پیشنهاد ارجاع به مراجع",
          `این پیشنهاد به مراجع نشان داده می‌شود تا دربارهٔ اشتراک ${contents} با ${item.display_name} تصمیم بگیرد.`,
          "ثبت پیشنهاد");
        if (!accepted || !panel.isConnected) return;
        await busy(propose, async () => {
          const referral = await submit({
            recipient_id: item.id, consultation_question: question,
          });
          if (panel.isConnected) location.hash = `referrals/${encodeURIComponent(referral.id)}`;
        });
      });
      return h("li", {}, h("div", { class: "meta" },
        h("strong", {}, item.display_name), h("small", {}, specialtyNames(item.specialties))), propose);
    });
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => lookup(target)) }, label);
    results.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "درمانگر دیگری برای این جست‌وجو پیدا نشد."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    filter = { q: query.value.trim(), specialty: specialty.value || null, available_soon: availability.checked };
    busy(search, () => lookup(1));
  });
  await lookup(1);
}

const part = (label, name) => h("div", {}, h("dt", {}, label), h("dd", {}, name || "درمانگر"));

function referralGoals(path, item, client) {
  const endpoint = `${path}/goals`;
  const content = h("div", { class: "stack", "aria-live": "polite" });
  const summary = h("summary", {}, client ? "اشتراک هدف‌های شخصی" : "هدف‌های به‌اشتراک‌گذاشته‌شده");
  const section = h("details", { class: "note stack" }, summary, content);
  let request = 0;
  async function load(sequence = ++request) {
    const state = await api("GET", endpoint);
    if (!section.isConnected || !section.open || sequence !== request) return;
    const { version, revision, preview, shared, shared_at } = state;
    const share = client && preview && preview !== shared && h("button", {
      class: "btn primary small", type: "button", onclick: async (event) => {
        const button = event.currentTarget;
        const confirmed = await confirmAction("اشتراک همین هدف‌ها",
          `${item.recipient} تا ${faDateTime(item.expires_at)} به متن نمایش‌داده‌شده دسترسی خواهد داشت.`,
          "تأیید اشتراک هدف‌ها");
        if (!confirmed || !button.isConnected) return;
        await busy(button, async () => {
          await api("PUT", endpoint, { version, revision });
          if (section.isConnected && section.open) await load();
        });
      } }, "اشتراک همین هدف‌ها");
    const revoke = client && shared && h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, async () => {
        await api("DELETE", endpoint);
        if (section.isConnected && section.open) await load();
      }) }, "پس گرفتن اشتراک هدف‌ها");
    content.replaceChildren(shared && h("p", { class: "exercise-text", dir: "auto" }, shared),
      shared_at && h("small", {}, `اشتراک در ${faDateTime(shared_at)}`),
      client && preview && preview !== shared && h("div", {},
        h("h3", {}, "پیش‌نمایش هدف‌های فعلی"), h("p", { class: "exercise-text", dir: "auto" }, preview)),
      !preview && !shared && h("p", { class: "muted" }, client
        ? "در پروندهٔ شخصی‌تان هنوز هدفی ثبت نشده است." : "هنوز هدفی به اشتراک گذاشته نشده است."),
      (share || revoke) && h("div", { class: "row" }, share, revoke));
  }
  section.addEventListener("toggle", () => {
    const sequence = ++request;
    content.replaceChildren();
    if (section.open) busy(summary, () => load(sequence));
  });
  return section;
}

async function showDetail(panel, identity, ctx) {
  const path = `${PATH}/${encodeURIComponent(identity)}`;
  const item = await api("GET", path);
  if (!panel.isConnected) return;
  const client = ctx.me.role === "client";
  const contents = item.consultation_question
    ? (item.summary ? "خلاصه و پرسش نظر دوم" : "پرسش نظر دوم") : "خلاصه";
  const term = h("select", {}, [1, 3, 7, 14].map((days) =>
    h("option", { value: days, selected: days === 14 }, `${fa(days)} روز`)));
  const scope = item.question_only_version && h("select", {},
    h("option", { value: item.question_only_version }, "فقط پرسش نظر دوم"),
    h("option", { value: item.consent_version }, "خلاصه و پرسش نظر دوم"));
  const selectedContents = () => scope && scope.value === item.question_only_version ? "پرسش نظر دوم" : contents;
  const approve = h("button", { class: "btn primary small", type: "button" }, `رضایت به اشتراک ${selectedContents()}`);
  if (scope) scope.addEventListener("change", () => {
    approve.textContent = `رضایت به اشتراک ${selectedContents()}`;
  });
  const withdraw = h("button", { class: "btn ghost small", type: "button" },
    item.status === "proposed" ? "نپذیرفتن ارجاع" : "پس گرفتن دسترسی");
  approve.addEventListener("click", async () => {
    const days = Number(term.value);
    const selected = selectedContents();
    const version = scope?.value ?? item.consent_version;
    const ok = await confirmAction(`اشتراک ${selected}`,
      `با رضایت شما، ${item.recipient || "درمانگر گیرنده"} می‌تواند به مدت ${fa(days)} روز همین نسخهٔ ${selected} را باز کند. هر زمان می‌توانید دسترسی آینده را پس بگیرید.`,
      "تأیید رضایت");
    if (!ok || !panel.isConnected) return;
    await busy(approve, async () => {
      await api("PUT", `${path}/consent`, { version, days });
      if (panel.isConnected) await ctx.rerender();
    });
  });
  withdraw.addEventListener("click", () => busy(withdraw, async () => {
    await api("DELETE", `${path}/consent`);
    if (panel.isConnected) await ctx.rerender();
  }));
  const respond = (decision, label) => h("button", { class: "btn ghost small", type: "button",
    onclick: async (event) => {
      const button = event.currentTarget;
    if (decision === "decline" && !await confirmAction("رد ارجاع", `دسترسی شما به ${contents} بسته می‌شود.`, "رد ارجاع")) return;
      if (decision === "complete" && !await confirmAction("ثبت پایان بررسی",
        "مراجع و درمانگر فرستنده تاریخ پایان بررسی را می‌بینند. دسترسی به محتوای ارجاع همچنان تابع رضایت مراجع است.", "ثبت پایان بررسی")) return;
      if (!panel.isConnected) return;
      await busy(button, async () => {
        await api("PUT", `${path}/response`, { decision });
        if (!panel.isConnected) return;
        if (decision === "decline") location.hash = "referrals";
        else await ctx.rerender();
      });
    } }, label);
  const open = item.status === "proposed" || item.status === "shared";
  const canRespond = item.received && item.status === "shared";
  const alternative = item.alternative_excluded_recipient && h("button", {
    class: "btn ghost small", type: "button",
    onclick: (event) => busy(event.currentTarget, () => renderProposal(panel, ctx.me.id,
      (payload) => api("POST", `${path}/alternative`, payload), item.alternative_excluded_recipient)),
  }, "پیشنهاد متخصص جایگزین");
  panel.replaceChildren(h("div", {}, statusChip(item)),
    h("dl", { class: "rows" }, part("درمانگر فرستنده", item.sender), part("درمانگر گیرنده", item.recipient),
      part("تاریخ جلسه", faDateTime(item.appointment_at)),
      item.review_completed_at && part("پایان بررسی", faDateTime(item.review_completed_at)),
      open && part("مهلت", faDateTime(item.expires_at))),
    item.unanswered_expiry && h("p", { class: "muted" }, "مهلت دسترسی پیش از پذیرش ارجاع به پایان رسید."),
    item.summary && h("article", { class: "note stack" }, h("h2", {}, "خلاصهٔ انتخاب‌شده"),
      h("p", { dir: "auto" }, item.summary)),
    item.consultation_question && h("article", { class: "note stack" },
      h("h2", {}, "پرسش برای نظر دوم"), h("p", { dir: "auto" }, item.consultation_question)),
    item.status === "shared" && (client || canRespond) && referralGoals(path, item, client),
    (item.written_opinion_shared || (item.consultation_question && item.status === "shared"
      && item.accepted_at && (client || canRespond))) && writtenOpinion(path, client, item.sender),
    h("div", { class: "row" }, scope && field("محتوای ارجاع", scope),
      client && item.status === "proposed" && field("مدت دسترسی گیرنده", term),
      client && item.status === "proposed" && approve,
      client && open && withdraw,
      canRespond && !item.accepted_at && respond("accept", "پذیرش برای بررسی"),
      canRespond && item.accepted_at && !item.review_completed_at && respond("complete", "ثبت پایان بررسی"),
      canRespond && !item.review_completed_at && respond("decline", "رد ارجاع"), alternative,
      !item.received && h("a", { class: "btn ghost small", href: `#referrals/${encodeURIComponent(identity)}/case` },
        "ارجاع‌های همین جلسه"), listLink()));
}

async function renderReferrals(view, ctx) {
  const [, item, booking] = location.hash.split("/");
  const panel = h("section", { class: "card stack" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "ارجاع‌های تخصصی")), panel);
  if (item === "create" && booking && ctx.me.role === "therapist") {
    return renderProposal(panel, ctx.me.id, (payload) => api("POST", PATH, { booking_id: booking, ...payload }));
  }
  const casePath = item && booking === "case" ? `${PATH}/${encodeURIComponent(item)}/case` : null;
  if (item && !casePath) return showDetail(panel, item, ctx);
  const status = h("select", {}, h("option", { value: "" }, "همهٔ وضعیت‌ها"),
    ...["proposed", "shared", "accepted", "reviewed", "declined", "closed"].map((value) => h("option", { value },
      { accepted: "پذیرفته‌شده", reviewed: "بررسی انجام‌شده" }[value] ?? states[value][0])));
  const direction = !casePath && ctx.me.role === "therapist" && h("select", {},
    h("option", { value: "" }, "همهٔ ارجاع‌ها"),
    h("option", { value: "sent" }, "ارجاع‌های فرستاده‌شده"),
    h("option", { value: "received" }, "ارجاع‌های دریافتی"));
  const list = h("div", { class: "stack", "aria-live": "polite" });
  panel.replaceChildren(casePath && h("div", { class: "row" }, h("h2", {}, "ارجاع‌های همین جلسه"), listLink()),
    h("div", { class: "row" }, field("وضعیت ارجاع", status),
      direction && field("فرستاده‌شده یا دریافتی", direction)), list);
  let latest = 0;
  async function load(page) {
    const request = ++latest;
    const query = new URLSearchParams({ page });
    if (status.value) query.set("status", status.value);
    if (direction && direction.value) query.set("direction", direction.value);
    const { items, count } = await api("GET", `${casePath ?? PATH}?${query}`);
    if (!list.isConnected || request !== latest) return;
    const rows = items.map((referral) => h("li", {}, h("div", { class: "meta" },
      h("strong", {}, (referral.received ? referral.sender : referral.recipient) || "درمانگر"),
      h("small", {}, faDateTime(referral.appointment_at)), statusChip(referral)),
    h("a", { class: "btn ghost small", href: `#referrals/${encodeURIComponent(referral.id)}` }, "باز کردن")));
    const go = (target, label) => h("button", { class: "btn ghost small", type: "button",
      onclick: (event) => busy(event.currentTarget, () => load(target)) }, label);
    list.replaceChildren(rows.length ? h("ul", { class: "docs" }, rows)
      : h("p", { class: "muted" }, "هنوز ارجاعی برای شما ثبت نشده است."),
    h("div", { class: "row" }, page > 1 && go(page - 1, "صفحهٔ قبل"),
      page * PAGE_SIZE < count && go(page + 1, "صفحهٔ بعد")));
  }
  status.addEventListener("change", () => busy(status, () => load(1)));
  if (direction) direction.addEventListener("change", () => busy(direction, () => load(1)));
  await load(1);
}

export const referralsTab = { id: "referrals", label: "ارجاع‌ها", render: renderReferrals };
