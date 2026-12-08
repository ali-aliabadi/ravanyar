---
id: SPEC-0139
title: Choose the reminder lead time on workshop calendar exports
status: draft
goal: 4
data: none
---

A workshop attendee can choose when their calendar app reminds them before
a reserved workshop. Existing clients still receive a thirty-minute default.

## Acceptance criteria

- [ ] The attendee can export reminders for the start time or a chosen
  lead time.
- [ ] Only an active upcoming reservation may export the file.
- [ ] The export still uses a private generic title and stores no preference
  on the user's account.

## Data

No new data is stored. The chosen offset applies to one existing private
calendar export. The application sends no notification.
