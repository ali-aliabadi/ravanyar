import { api, busy, fa, field, h } from "./lib.js";

export function revenuePreview(path, { title, recipientLabel, recipientField }) {
  const rate = h("input", { type: "number", min: 0, max: 100, step: 0.01,
    inputmode: "decimal", required: true });
  const submit = h("button", { class: "btn ghost small", type: "submit" }, "محاسبهٔ سهم‌ها");
  const result = h("div", { class: "stack", role: "status" });
  const form = h("form", { class: "stack" }, h("div", { class: "row" },
    field("درصد فرضی کمیسیون", rate), submit), result);
  rate.addEventListener("input", () => result.replaceChildren());
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const selected = rate.value;
    const bps = Math.round(rate.valueAsNumber * 100);
    busy(submit, async () => {
      const split = await api("GET", `${path}?basis_points=${bps}`);
      if (!form.isConnected || rate.value !== selected) return;
      const money = (value) => `${fa(BigInt(value).toLocaleString("fa-IR"))} ریال`;
      result.replaceChildren(h("small", {}, `جمع اقلام آزمایشی: ${money(split.subtotal_rial)}`),
        h("small", {}, `سهم آزمایشی روان‌یار: ${money(split.platform_rial)}`),
        h("small", {}, `${recipientLabel}: ${money(split[recipientField])}`));
    });
  });
  return h("details", {}, h("summary", {}, title), form);
}
