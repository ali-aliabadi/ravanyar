import { api, faDay, faTime, field, h } from "./lib.js";

const when = (date) => `${faDay(date)}، ${faTime(date)}`;

export async function workshopCertificate(view, id) {
  const section = h("article", { class: "card stack workshop-certificate" });
  const toolbar = h("div", { class: "hero" }, h("h1", {}, "گواهی حضور"),
    h("a", { class: "btn ghost small", href: "#workshops/registrations" }, "بازگشت به رزروها"));
  view.replaceChildren(toolbar, section);
  const data = await api("GET", `/workshops/${encodeURIComponent(id)}/attendance-certificate`);
  if (!section.isConnected) return;
  const printedName = h("p", { dir: "auto", hidden: true });
  const name = h("input", { type: "text", maxlength: 80, dir: "auto", autocomplete: "off" });
  name.addEventListener("input", () => {
    printedName.textContent = name.value.trim();
    printedName.hidden = !printedName.textContent;
  });
  toolbar.append(h("div", { class: "card stack" }, field("نام روی گواهی (اختیاری)", name),
    h("div", {}, h("button", { type: "button", class: "btn primary", onclick: () => window.print() }, "چاپ گواهی"))));
  section.append(h("h2", {}, "گواهی ثبت حضور در کارگاه"),
    h("p", { class: "muted" }, "روان‌یار"), printedName,
    h("h3", { dir: "auto" }, data.title),
    h("p", {}, `زمان کارگاه ${when(data.start_at)}`),
    h("p", {}, `زمان ثبت حضور ${when(data.attended_at)}`),
    h("p", {}, "شناسهٔ گواهی ", h("code", { dir: "ltr" }, data.reference)));
}
