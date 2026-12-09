---
id: SPEC-0217
title: Edit the remaining tasks in a recurring personal plan
status: draft
goal: 2
data: identifying
---

# Edit the remaining tasks in a recurring personal plan

Supports MVP capability 11. The owner can update the title and priority of
all incomplete occurrences due today or later from one form.

## Acceptance criteria

- The planner offers an edit form for recurring plans, alongside the
  existing single-task edit and stop actions.
- Only incomplete dated tasks due today or later in Tehran change.
  Completed, undated and past tasks keep their history.
- The edit preserves event IDs, deadlines, recurrence, progress, and other
  plans. Unknown and other-account series return 404. A series without
  eligible occurrences returns 409.
- Updates run in one transaction and retain the existing encrypted storage.

## Data

- **Stored:** Updated title and priority on existing private tasks.
- **Encrypted:** The existing task envelope and owner key protect the edits.
- **Access:** Only the owner can edit their own recurring plan.
- **Consent:** The owner submits the edit form after seeing its scope.
- **Sent outside:** Nothing.
- **Retention:** Existing task deletion and account deletion apply.
