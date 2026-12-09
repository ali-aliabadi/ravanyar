---
id: SPEC-0339
title: Show overdue assigned exercises in the private planner
status: draft
goal: 2
data: clinical
---

# Show overdue assigned exercises in the private planner

The client can review and finish overdue exercises assigned by their therapist
alongside their personal tasks in the MVP planner.

## Acceptance criteria

- The overdue view lists pending assignments due in the seven preceding Tehran dates. Today's, older, undated and completed assignments are excluded.
- Marking an exercise done reuses its existing completion operation and updates the overdue list. The new state is visible in the ordinary exercise views.
- The overdue personal task list keeps its filters, controls and pagination.

## Data

- **Stored:** Nothing new. The completion change uses the existing encrypted exercise record.
- **Encrypted:** No changes to exercise encryption or date lookup.
- **Consent:** Only the client can open the view or mark an exercise done. Treating therapists continue to see the existing completion status.
- **Retention:** No saved list or reminders. Existing exercise retention applies.
- **Access:** Use the existing owner-scoped, audited deadline read. Return the same limited metadata as the private weekly agenda.
- **Sent outside:** Nothing.
