import { api, busy, h } from "./lib.js";

const PATH = "/me/academic-study-progress";

export function studyProgressButton(id) {
  return h("button", { type: "button", class: "btn ghost small", hidden: true,
    "data-study-material": id, "aria-pressed": "false" }, "مطالعه کردم");
}

export async function showStudyProgress(panel) {
  const marks = new Set(await api("GET", PATH));
  if (!panel.isConnected) return;
  for (const button of panel.querySelectorAll("[data-study-material]")) {
    const material = button.dataset.studyMaterial;
    const update = (studied) => {
      button.setAttribute("aria-pressed", String(studied));
      button.classList.toggle("primary", studied);
      button.classList.toggle("ghost", !studied);
    };
    update(marks.has(material));
    button.hidden = false;
    button.addEventListener("click", () => busy(button, async () => {
      const studied = button.getAttribute("aria-pressed") !== "true";
      await api("PUT", `${PATH}/${encodeURIComponent(material)}`, { studied });
      if (button.isConnected) update(studied);
    }));
  }
}
