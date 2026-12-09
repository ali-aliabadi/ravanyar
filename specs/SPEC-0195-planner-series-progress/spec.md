---
id: SPEC-0195
title: Show private progress for a recurring planner task
status: draft
goal: 2
data: clinical
---

# Show private progress for a recurring planner task

Supports capability 11. A client can see how many occurrences they marked
complete across a daily or weekly plan, even when viewing a single week.

## Acceptance criteria

- The client can open progress from a recurring task to see completed and total occurrences
  across that series. One-off tasks offer no series progress.
- Changing completion, deleting an occurrence or stopping a series updates the
  count on its next read. Only retained tasks count.
- Another account cannot access the summary. An absent series returns 404.
- The response gives task counts only. It does not assess clinical outcomes.

## Data

- **Stored:** No new data. The existing encrypted occurrences supply the counts.
- **Encrypted:** The completion state and dates remain protected with the owner's
  key and row-specific associated data.
- **Access:** Only the client who owns the series can read the summary. The read
  uses the existing planner audit.
- **Consent:** The client reads their own planner.
- **Retention:** Existing task deletion and account erasure apply.
- **Sent outside:** None.
