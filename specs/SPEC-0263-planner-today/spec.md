---
id: SPEC-0263
title: Focus the personal planner on tasks due today
status: draft
goal: 2
data: clinical
---

# Focus the personal planner on tasks due today

Supports MVP capability 11. The private planner offers a direct Today view for clients
who want to see their personal tasks due on the current Tehran date.

## Acceptance criteria

- The Today tab limits the task list to the current Tehran date before pagination.
  Existing all-task and weekly views remain available.
- Creating a task from Today starts with that date selected. The list supports the same
  edit, completion, deletion and recurrence as the standard task list.
- The existing client-only task endpoint accepts a single-date filter. Providing it
  together with a week returns a validation error. The result is private and non-cacheable.

## Data

- **Stored:** No new data. The existing task list looks up the selected day.
- **Encrypted:** Tasks use their existing owner key and row location. The day lookup
  uses the existing account-scoped blind index.
- **Consent:** The client chooses to open their own planner and select Today.
- **Retention:** The existing task lifecycle and deletion rules apply.
- **Access:** Only the task owner can read the list. Payload access continues to be logged.
- **Sent outside:** Nothing.
