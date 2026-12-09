import { api, busy, chip, confirmAction, faDateTime, h } from "./lib.js";
import { authorCredit, resourceLabels } from "./explore.js";

const PATH = "/admin/resource-reviews";

async function renderResourceReviews(view) {
  const list = h("div", { class: "stack", "aria-live": "polite" });
  view.replaceChildren(h("div", { class: "hero" }, h("h1", {}, "بازبینی منابع اکسپلور")), list);

  async function load() {
    const items = await api("GET", PATH);
    if (!list.isConnected) return;
    list.replaceChildren(...items.map(({ resource, catalog_fingerprint, withdrawn_at }) => {
      const reviewed = resource.editorial_reviewed_at;
      const path = `${PATH}/${encodeURIComponent(resource.id)}`;
      const review = !withdrawn_at && button(reviewed ? "بازبینی دوباره" : "ثبت بازبینی", "مشخصات و پیوند منبع فعلی را بررسی کرده‌ام.",
        () => api("PUT", path, { catalog_fingerprint }));
      const clear = reviewed && button("حذف نشان بازبینی", "تاریخ بازبینی روان‌یار دیگر روی این منبع نمایش داده نمی‌شود.",
        () => api("DELETE", path));
      const visibility = withdrawn_at
        ? button("انتشار دوباره", "مشخصات و پیوند فعلی را بازبینی کرده‌ام و منبع آمادهٔ انتشار است.",
          () => api("POST", `${path}/restore`, { catalog_fingerprint }))
        : button("توقف انتشار", "منبع از اکسپلور و پیوند تمرین‌ها برداشته می‌شود.",
          () => api("POST", `${path}/withdraw`));
      return h("article", { class: "card stack" }, h("h2", { dir: "auto" }, resource.title),
        h("p", {}, resource.description), h("small", { class: "muted" }, resource.publisher, "، ", resourceLabels(resource)),
        authorCredit(resource),
        resource.source_date && h("small", { class: "muted" },
          resource.date_kind === "reviewed" ? "بازبینی ناشر در " : "انتشار در ",
          h("time", { datetime: resource.source_date }, new Date(resource.source_date).toLocaleDateString("fa-IR", { timeZone: "UTC" }))),
        h("div", { class: "row" }, withdrawn_at ? chip("انتشار متوقف شده", "off") : reviewed
          ? h("time", { datetime: reviewed }, `بازبینی ${faDateTime(reviewed)}`) : chip("در انتظار بازبینی"),
        h("a", { class: "btn ghost small", href: resource.url, target: "_blank", rel: "noopener noreferrer" }, "منبع اصلی"),
        review, clear, visibility));
    }));
  }

  function button(label, prompt, act) {
    const control = h("button", { type: "button", class: "btn ghost small", onclick: async () => {
      if (!await confirmAction(label, prompt, label) || !control.isConnected) return;
      await busy(control, async () => {
        await act();
        if (list.isConnected) await load();
      });
    } }, label);
    return control;
  }

  await load();
}

export const resourceReviewsTab = { id: "resource-reviews", label: "بازبینی منابع", render: renderResourceReviews };
