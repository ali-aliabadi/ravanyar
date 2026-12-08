---
id: SPEC-0114
title: Show active care-goal review days in the private planner
status: draft
goal: 2
data: clinical
---

The client's weekly agenda includes review days for their active care goals.
Each day links back to the private record.

## Acceptance criteria

- [ ] Only the owner sees scheduled review days in the chosen Tehran week.
- [ ] Several goals due for review on the same day get one agenda entry.
- [ ] Clearing a date or closing a goal removes its entry unless another active
  goal still uses that date.
- [ ] The planner response includes dates and lets the client open their record
  for the underlying details.

## Data

- **Stored:** Nothing new. The planner reads existing encrypted review dates.
- **Encrypted:** Review dates remain sealed with the client's data key.
- **Consent:** The treating therapist confirms the review date.
- **Retention:** Follows the source goals and account erasure rules.
- **Access:** The authenticated client owns the planner view. Review-date reads
  are visible under the current care goal access policy.
- **Sent outside:** Nothing.
