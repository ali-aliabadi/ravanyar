import { h } from "./lib.js";

export function worksheetPanel(text) {
  return text && h("details", {},
    h("summary", {}, "کاربرگ تمرین"),
    h("p", { class: "learning-text", dir: "auto" }, text));
}
