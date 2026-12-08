---
id: SPEC-0029
title: Schedule and stop weekly personal tasks
status: draft
goal: 2
data: clinical
---

A client can create a weekly personal task series from a selected Tehran date. Each
occurrence has its own completion state and appears in the appropriate calendar week.
The client can stop future unfinished occurrences while keeping their history.

## Acceptance criteria

- [ ] A single schedule creates two through eight weekly occurrences in one transaction.
- [ ] The first and last dates are inside the existing personal planner deadline range.
- [ ] Opening, editing, or completing one occurrence keeps the others independent.
- [ ] Stopping cancels today’s and later unfinished occurrences and preserves earlier or
  completed entries. Another account cannot discover or stop the series.

## Data

- **Stored:** An optional opaque group ID on each existing planner row. Dates, task
  titles, priorities and completion remain in the individually encrypted payloads.
- **Encrypted:** The existing client-key encryption and account-scoped date lookup apply.
- **Consent:** The client explicitly chooses the number of weeks. No notifications are sent.
- **Retention:** Individual or series cancellation removes the affected rows. Deleting the
  account erases all associated tasks and their key.
- **Access:** Owner only, with the existing planner audit reasons.
- **Sent outside:** No calendar provider, SMS service or other third party receives a task.
