import { api, faDay, faTime, h } from "./lib.js";
import { certificatePrintControls } from "./print-certificate.js";

const when = (date) => `${faDay(date)}، ${faTime(date)}`;

export async function workshopCertificate(view, id) {
  const section = h("article", { class: "card stack workshop-certificate certificate" });
  const toolbar = h("div", { class: "hero" }, h("h1", {}, "گواهی حضور"),
    h("a", { class: "btn ghost small", href: "#workshops/registrations" }, "بازگشت به رزروها"));
  view.replaceChildren(toolbar, section);
  const data = await api("GET", `/workshops/${encodeURIComponent(id)}/attendance-certificate`);
  if (!section.isConnected) return;
  const controls = certificatePrintControls();
  toolbar.append(controls.toolbar);
  section.append(h("h2", {}, "گواهی ثبت حضور در کارگاه"),
    h("p", { class: "muted" }, "روان‌یار"), controls.printedName,
    h("h3", { dir: "auto" }, data.title),
    h("p", {}, `زمان کارگاه ${when(data.start_at)}`),
    h("p", {}, `زمان ثبت حضور ${when(data.attended_at)}`),
    h("p", {}, "شناسهٔ گواهی ", h("code", { dir: "ltr" }, data.reference)));
}
