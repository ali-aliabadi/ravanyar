---
id: SPEC-0048
title: Let clients rate their experience after a booked session
status: draft
goal: 3
data: clinical
---

A client can save, change or remove a private experience rating for an appointment after
its scheduled end. Their booking history shows where to open the feedback. The rating is
private to the client in this release.

## Acceptance criteria

- [ ] Only the client attached to a booked session can manage its rating after the scheduled session ends.
- [ ] The rating accepts one score from 1 through 5, and retrying a save updates the same entry.
- [ ] Scores are encrypted and are unavailable to therapists, administrators and other clients.
- [ ] Removing the rating or deleting the client account removes the encrypted score.

## Data

- **Stored:** The associated opaque booking ID and ciphertext for a numeric score.
- **Encrypted:** The score uses the client’s data key and the booking-bound rating location.
- **Consent:** The client independently saves the feedback. There is no publication, internal analytics or clinician access in this increment.
- **Retention:** The client can remove the rating. Account deletion removes it and shreds the key.
- **Access:** Client owner only, with the journal-style access decision recorded when opening a score.
- **Sent outside:** No feedback or session data goes outside Ravanyar.
