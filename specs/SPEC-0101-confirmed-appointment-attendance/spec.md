---
id: SPEC-0101
title: Confirm whether a booked appointment took place
status: draft
goal: 1
data: clinical
---

After the call window closes, the treating therapist can confirm that the
appointment took place, did not take place or was interrupted. The client can
read that status in their appointment history. The therapist can correct or clear
the mark.

## Acceptance criteria

- [ ] Only the approved therapist assigned to a past, non-cancelled booking can
  save or clear its attendance.
- [ ] The client and authorized therapist can see the saved result. The app
  displays an unrecorded state until the therapist confirms.
- [ ] Saving attendance leaves payment, notes, feedback and appointment time intact.
- [ ] Erasing either account removes the attendance entry.

## Data

- **Stored:** One result on the booking, with no free-text clinical content.
- **Encrypted:** The result uses the client's data key and the booking-specific field binding.
- **Consent:** The therapist explicitly confirms the status. The client sees it in their private history.
- **Retention:** The therapist can clear the result. Erasure by either participant removes it.
- **Access:** The booked client and current approved treating therapist. Clinical reads are audited.
- **Sent outside:** Nothing.
