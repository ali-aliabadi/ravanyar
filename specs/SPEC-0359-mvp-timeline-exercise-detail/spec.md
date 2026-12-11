---
id: SPEC-0359
title: Open the selected exercise from the care timeline
status: draft
goal: 1
data: clinical
---

# Open the selected exercise from the care timeline

The client can open the exercise attached to a timeline event. This supports
the care record in MVP capability 3.

## Acceptance criteria

- An exercise event opens the exact assignment regardless of its position in
  the exercise list. A client can complete or reopen it from the detail, using
  the same controls and rules as the full exercise list.
- A withdrawn or unavailable assignment shows an unavailable state. The client
  can return to the timeline or see all assignments.
- The timeline remains metadata-only. The detail uses the existing exercise
  read grant and audit and returns only the owning client's selected entry
  with `no-store`.

## Data

- **Stored:** No new fields. Completion uses the existing exercise payload.
- **Encrypted:** The selected assignment stays sealed under the client's key.
- **Access:** The client who owns the exercise. Existing exercise auditing applies.
- **Consent:** Opening an assignment grants nobody else access.
- **Retention:** Existing withdrawal and account erasure remove the item.
- **Sent outside:** None. An existing resource link keeps its referrer policy.
