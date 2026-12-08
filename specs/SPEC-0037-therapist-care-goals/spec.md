---
id: SPEC-0037
title: Record therapist-authored care goals across appointments
status: draft
goal: 1
data: clinical
---

After a completed appointment, the approved therapist can record a goal for the client and
track it across their later appointments. The client can see the therapist’s goals and progress
in the clinical record alongside their separate private self-report.

## Acceptance criteria

- [ ] Only the approved therapist from a completed appointment can create a goal for its client.
- [ ] The author can see the same goals from a later completed appointment with that client and can set the status to active, reached, or closed.
- [ ] The client can view their own goals. Other clients and therapists cannot read or change them.
- [ ] Clinical reads appear in the client’s access history. Goal labels and status are encrypted before storage.

## Data

- **Stored:** Opaque goal and appointment IDs, creation and update times, and encrypted payload.
- **Encrypted:** Goal wording and state use the client’s data key and goal-specific associated data.
- **Consent:** A therapist enters the goal as part of their direct care with an existing completed booking. There is no third-party sharing or machine-generated clinical claim.
- **Retention:** Goals remain while both accounts are active. Account deletion removes the affected entries and client deletion shreds the data key.
- **Access:** Client and author only. Reads write an access-log decision with the existing opaque identifiers.
- **Sent outside:** No goal wording, status or metadata leaves Ravanyar.
