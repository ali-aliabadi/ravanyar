import { faDay, h, tehranDay, tehranIso } from "./lib.js";

const DAY_MS = 86_400_000;
const DEADLINE_HORIZON = 60; // matches planner_dates.py
export const MAX_DAILY_OCCURRENCES = DEADLINE_HORIZON + 1;

export const dayLabel = (day) => faDay(tehranIso(day, "12:00"));
export const shiftDay = (day, offset) =>
  tehranDay(Date.parse(`${day}T12:00:00Z`) + offset * DAY_MS);

export function currentWeek() {
  const today = tehranDay(Date.now());
  const weekday = new Date(`${today}T12:00:00Z`).getUTCDay();
  return shiftDay(today, -((weekday + 1) % 7)); // Tehran's week starts Saturday
}

export function deadlineOptions(select, selected = "", span = 0) {
  const today = tehranDay(Date.now());
  const days = Array.from({ length: MAX_DAILY_OCCURRENCES - span },
    (_, index) => shiftDay(today, index));
  if (!span && selected && !days.includes(selected)) days.unshift(selected);
  select.replaceChildren(h("option", { value: "" }, "بدون مهلت"),
    ...days.map((day) => h("option", { value: day }, dayLabel(day))));
  select.value = days.includes(selected) ? selected : "";
}
