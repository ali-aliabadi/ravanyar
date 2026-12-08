---
id: SPEC-0100
title: Export discreet recurring journal reminders
status: draft
goal: 2
data: none
---

A client can download a personal calendar file from the private journal, using a
chosen start date and Tehran time. The event can repeat daily for four weeks or
weekly for eight weeks. It uses a generic title suitable for a calendar preview.

## Acceptance criteria

- [ ] A signed-in client selects a future local time and a daily or weekly schedule.
- [ ] The file contains an alarm at the chosen time and ends after 28 daily or 8
  weekly occurrences.
- [ ] The file includes no journal contents, therapy labels, URLs, or account IDs.
- [ ] The app stores no reminders and sends no notifications. The client imports,
  changes, or removes the schedule in their own calendar.
