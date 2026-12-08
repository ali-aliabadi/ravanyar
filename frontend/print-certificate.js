import { field, h } from "./lib.js";

export function certificatePrintControls() {
  const printedName = h("p", { dir: "auto", hidden: true });
  const name = h("input", { type: "text", maxlength: 80, dir: "auto", autocomplete: "off" });
  name.addEventListener("input", () => {
    printedName.textContent = name.value.trim();
    printedName.hidden = !printedName.textContent;
  });
  const print = h("button", { type: "button", class: "btn primary", onclick: () => window.print() }, "چاپ گواهی");
  return {
    printedName,
    toolbar: h("div", { class: "card stack" }, field("نام روی گواهی (اختیاری)", name), h("div", {}, print)),
  };
}
