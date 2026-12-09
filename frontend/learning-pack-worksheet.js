import { busy, download, h } from "./lib.js";

export function worksheetPanel(text, downloadPath) {
  return text && h("details", {},
    h("summary", {}, "کاربرگ تمرین"),
    h("p", { class: "learning-text", dir: "auto" }, text),
    downloadPath && h("div", { class: "row" },
      h("button", { type: "button", class: "btn ghost small",
        onclick: (event) => busy(event.currentTarget, () => download(downloadPath, "worksheet.txt")),
      }, "دانلود کاربرگ"),
      h("small", { class: "muted" }, "فایل دانلودشده شناسهٔ نسخهٔ شخصی دارد.")));
}
