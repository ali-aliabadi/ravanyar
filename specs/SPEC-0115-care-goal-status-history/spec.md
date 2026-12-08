---
id: SPEC-0115
title: Keep a private history of care goal status changes
status: draft
goal: 1
data: clinical
---

A client and their treating therapist can review the recorded statuses of a
care goal. A new goal starts with an active entry, and each actual status
change keeps its time. New changes on earlier goals start their history.

## Acceptance criteria

- [ ] Creation and subsequent status changes append events in the same
  transaction as the current goal.
- [ ] Repeating a save or changing only the scheduled review day creates no
  status event.
- [ ] The client and current approved treating therapist can page through the
  history. Reads use the existing care goal audit policy.
- [ ] Erasing either participant removes the goal and its history.

## Data

- **Stored:** A timestamp and encrypted status event on the existing goal.
- **Encrypted:** The status is sealed under the client's key and bound to its
  event row and field.
- **Consent:** The treating therapist confirms each state change.
- **Retention:** History follows goal and account erasure.
- **Access:** The booked client and current approved treating therapist.
- **Sent outside:** Nothing.
