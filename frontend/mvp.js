// Staging shows capabilities 1, 2, 3, 23, 4, 5, 11 and 16. This only controls the UI.
export const SHOW_POST_MVP = false;

// An empty list permits the tab alone. Directory and exercise details use IDs directly.
const MVP = {
  find: "*",
  bookings: ["call", "checkout", "receipts", "pending-payments", "attendance", "consent", "support"],
  record: ["timeline", "sharing", "note", "goals"],
  exercises: "*",
  planner: ["today", "overdue", "week"],
  journal: [],
  explore: ["questions", "assigned"],
  guide: ["devices", "trusted-contact"],
  account: [],
  profile: [],
  slots: ["call", "prepare", "consent", "support"],
  notes: ["attendance", "consent", "support"],
  "journal-shares": [],
  review: [],
  "payment-reviews": ["appointments"],
  "technical-reviews": [],
  "appointment-metrics": [],
  "resource-reviews": [],
};

export function visibleRoute(hash) {
  if (SHOW_POST_MVP) return true;
  const [tab, section] = hash.slice(1).split("/");
  if (!Object.hasOwn(MVP, tab)) return false;
  return !section || MVP[tab] === "*" || MVP[tab].includes(section);
}
