---
id: SPEC-0358
title: Choose weekdays for the private planner reminder
status: draft
goal: 2
data: clinical
---

# Choose weekdays for the private planner reminder

Clients can select the Tehran weekdays when their existing in-app planner
reminder is active. This adds frequency control for MVP capability 11.

## Acceptance criteria

- The planner shows weekdays in Saturday-to-Friday order. A client can save
  any nonempty selection alongside the current reminder time or turn the
  reminder off.
- Existing daily schedules remain daily. A time update from a client that
  omits the weekday field preserves any saved weekday selection.
- On an unselected day the reminder remains hidden. An open app receives the
  next scheduled check across the week boundary. A visible notice still
  expires at Tehran midnight or is dismissed explicitly.
- Reminder access, privacy, and screen exclusions remain those of the existing
  in-app reminder.

## Data

- **Stored:** Selected weekday numbers alongside the existing time and last
  dismissal date.
- **Encrypted:** The existing sealed planner preference holds all three fields.
- **Access:** The account owner. Existing read-audit behavior applies.
- **Consent:** The account owner explicitly saves or disables the reminder.
- **Retention:** Disabling the reminder or erasing the account clears the selection.
- **Sent outside:** None.
