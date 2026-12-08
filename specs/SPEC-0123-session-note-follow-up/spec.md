---
id: SPEC-0123
title: Record therapist-confirmed follow-up alongside a session note
status: draft
goal: 1
data: clinical
---

The therapist can add a short follow-up when writing or confirming a session
note, then edit or clear it. The client can revisit it in the private
confirmed summary.

## Acceptance criteria

- [ ] Only the session's active, approved therapist can enter or edit follow-up.
- [ ] The existing client scope, confirmation and cache controls apply.
- [ ] The ordinary summary can be saved independently. Older editors preserve
  a saved follow-up and the current editor can explicitly clear it.
- [ ] A follow-up is not included in the existing referral-summary selection.
  It is not sent to the assistant or copied into cross-account messages.

## Data

- **Stored:** Optional therapist-authored follow-up attached to the session note.
- **Encrypted:** Client-key encryption with session and column binding.
- **Consent:** The therapist confirms before the client sees the text. No extra
  third-party or inter-professional disclosure is created.
- **Retention:** Session notes retain their existing deletion and privacy behavior.
- **Access:** Only the approved session therapist and the client can read a
  confirmed follow-up. Every content read uses the session note access log.
- **Sent outside:** Nothing.
