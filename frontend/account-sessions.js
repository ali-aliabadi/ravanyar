import { busy, chip, faDateTime, h } from "./lib.js";
import { listingPanel } from "./catalog-listing.js";

export function accountSessionPanel() {
  const summary = h("summary", {}, "نشست‌های ورود معتبر");
  const panel = h("details", {}, summary);
  const timestamp = (value) => h("time", { datetime: value }, faDateTime(value));
  function show(entry) {
    return h("article", { class: "note stack" },
      entry.is_current && chip("همین نشست", "ok"),
      h("div", {}, "زمان ورود ", timestamp(entry.created_at)),
      h("div", {}, "اعتبار تا ", timestamp(entry.expires_at)));
  }
  function refresh() {
    panel.replaceChildren(summary);
    if (!panel.open) return;
    const list = h("div", { class: "stack", "aria-live": "polite" });
    panel.append(list);
    return busy(null, () => listingPanel(list, "/me/sessions", show, "نشست معتبری پیدا نشد.")(1));
  }
  function close() {
    panel.open = false;
    panel.replaceChildren(summary);
  }
  panel.addEventListener("toggle", refresh);
  return { panel, refresh, close };
}
