---
id: SPEC-0264
title: Remind clients about today's tasks inside the signed-in app
status: draft
goal: 2
data: clinical
---

# Remind clients about today's tasks inside the signed-in app

Supports MVP capability 11. A client can opt into a private in-app reminder for unfinished
personal tasks due on the current Tehran date. It links to the existing Today view.

## Acceptance criteria

- The reminder is off by default. Enabling it in the planner applies to the current open
  page until sign-out or reload. The client can turn it off or dismiss it for the day.
- The reminder appears only on ordinary signed-in client screens while the page is visible.
  It skips the planner, live rooms and private payment screens.
- Only the owner can query their due state. It returns one Boolean for unfinished tasks due
  today. It has no task titles, counts, booking data or clinical content in the notice.
- The check refreshes when the client returns to the page and at the next Tehran day boundary.

## Data

- **Stored:** No new server data beyond existing access logs. The current preference and
  any same-day dismissal stay in memory on the open page.
- **Encrypted:** The existing account-scoped date index and encrypted task payloads apply.
- **Consent:** The client explicitly enables the reminder in the planner and can turn it off.
- **Retention:** Open-page preferences are discarded on sign-out or reload. Task and access
  log retention are unchanged.
- **Access:** Only the active owner can request the result. Task reads use the existing
  planner grant and access log. The response is non-cacheable.
- **Sent outside:** Nothing. No operating system notifications, email, SMS or push.
