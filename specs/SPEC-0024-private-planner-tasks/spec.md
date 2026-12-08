---
id: SPEC-0024
title: Manage private tasks and view a personal week
status: draft
goal: 2
data: clinical
---

A client can add, edit, complete, reopen, and remove their own planner tasks. They can flag a
task as high priority and set an optional due day. The weekly calendar shows tasks due in the
selected Tehran week, starting Saturday. The all-tasks view includes tasks without a due day.

## Acceptance criteria

- [ ] A client can manage their own tasks and review dated tasks by week.
- [ ] Changes to completion do not overwrite a task's title, priority, or due day.
- [ ] Only the client can list, change, or delete their tasks. Exercise and appointment data
  retain their existing permissions.
- [ ] The database stores no plaintext task title, priority, completion, or due day.

## Data

- **Stored:** Opaque task and account IDs, creation time, encrypted content, and optional
  account-scoped keyed date index for calendar queries.
- **Encrypted:** Task title, priority, completion and due day are sealed with the owner's
  account key and task-specific binding.
- **Consent:** The client creates and edits their own tasks. There is no sharing control on
  this screen.
- **Retention:** Deleting a task removes its ciphertext and date index. Account deletion
  removes all tasks and shreds their key.
- **Access:** Owner only. Every list that opens task data records an access-log entry.
- **Sent outside:** No task or calendar selection goes to third parties.
