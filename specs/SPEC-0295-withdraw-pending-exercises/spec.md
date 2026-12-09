---
id: SPEC-0295
title: Withdraw an unfinished assigned exercise
status: draft
goal: 2
data: clinical
---

# Withdraw an unfinished assigned exercise

Supports adjusting an exercise plan in MVP capability 11. An approved therapist
can withdraw an individual pending assignment from a finished session.

## Acceptance criteria

- Only the treating therapist on the selected finished booking can withdraw the
  exercise, after confirming the action in the exercise list.
- A withdrawn exercise disappears from the client and therapist lists, planner and
  assigned resources. Each other occurrence and every completed exercise is kept.
- Withdrawing and completing the same row are serialized. Once withdrawal commits,
  the client cannot update the exercise or make a new reminder download.

## Data

- **Stored:** No new data. The selected unfinished encrypted row is removed.
- **Encrypted:** Existing exercises remain sealed under the client's key and row location.
- **Consent:** The treating therapist confirms withdrawal of the individual assignment.
- **Retention:** Completed work and the usual private access history are retained.
- **Access:** The ordinary approval, finished-booking and audited exercise checks apply.
- **Sent outside:** Nothing. An already downloaded calendar file is managed by its owner.
