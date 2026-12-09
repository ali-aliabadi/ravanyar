---
id: SPEC-0319
title: Find recent overdue personal tasks
status: draft
goal: 2
data: identifying
---

# Find recent overdue personal tasks

The private planner shows unfinished personal tasks whose deadlines fell in
the previous seven Tehran calendar days. This serves task review and priority
management in MVP capability 11.

## Acceptance criteria

- The recent overdue view excludes completed tasks, today's tasks, tasks with
  no date and tasks past the seven-day window.
- Owners can complete or reschedule items from the view; the list refreshes.
- Other accounts never see the owner's tasks and filtering precedes pagination.

## Data

- **Stored:** No new data. Existing keyed due-day indexes locate candidate rows.
- **Encrypted:** Task text and completion remain in the existing encrypted payload.
- **Consent:** A signed-in client chooses to view the private planner.
- **Retention:** Task retention and deletion are unchanged.
- **Access:** The task owner, under the existing planner purpose grant.
- **Sent outside:** Nothing.
