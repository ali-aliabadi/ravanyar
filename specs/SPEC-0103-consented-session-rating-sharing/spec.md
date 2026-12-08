---
id: SPEC-0103
title: Let clients share a completed-session rating with their treating therapist
status: draft
goal: 3
data: clinical
---

A rating starts private. A client can share the current rating with the
therapist who provided that session, after confirming that the therapist will
know which appointment the rating concerns. The client can revoke access.

## Acceptance criteria

- [ ] Saving a rating keeps it private until the client confirms the current
  sharing terms. An old consent version cannot enable sharing.
- [ ] Shared scores appear only for the approved therapist on the exact booking.
  The therapist sees the existing structured scores.
- [ ] Changing or deleting the rating withdraws the prior share. Repeating an
  unchanged save keeps the active grant.
- [ ] A previously opened confirmation cannot reopen a withdrawn share.
- [ ] Sharing and withdrawing leave the client's private rating available.
- [ ] Reading a shared rating is recorded in the client's access history.

## Data

- **Stored:** The current sharing version, agreement date and withdrawal date
  on the existing rating.
- **Encrypted:** The existing result remains under the client's key.
- **Consent:** A separate choice names the treating role and the associated appointment.
- **Retention:** Sharing ends on withdrawal, a change to the scores, or rating
  or account deletion.
- **Access:** The owner and, while an explicit grant is active, the approved
  treating therapist on that appointment.
- **Sent outside:** Nothing.
