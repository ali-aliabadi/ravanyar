---
id: SPEC-0214
title: Export the remaining reminders in a recurring plan
status: draft
goal: 2
data: identifying
---

# Export the remaining reminders in a recurring plan

Supports MVP capability 11. People can download one calendar file for the
upcoming work in a recurring personal plan.

## Acceptance criteria

- The planner offers calendar download for a recurring plan with a chosen
  Tehran time and reminder offset. One file contains the future incomplete
  occurrences only, with independent event IDs and an alarm per event.
- Exports preserve the original Tehran due date after converting to UTC.
  Titles remain generic and the file carries no personal task text.
- Only the plan owner can export. Unknown plans return an unavailable
  result. An existing plan without upcoming work returns a conflict.
- Single-task calendars keep their existing IDs and behavior.

## Data

- **Stored:** No additional rows. Read the owner's existing encrypted tasks.
- **Encrypted:** Task details use the existing owner key and row location.
- **Access:** Only the owner can download. The export contains generic labels,
  opaque event IDs, times and the requested alarms.
- **Consent:** The user explicitly chooses to download the reminders.
- **Sent outside:** The app sends nothing to a calendar provider. The user
  chooses whether and where to import the downloaded file.
- **Retention:** Task retention stays the same. The owner controls files
  downloaded to their device.
