---
id: SPEC-0272
title: Record a clinician-confirmed treatment plan with the session note
status: draft
goal: 1
data: clinical
---

# Record a clinician-confirmed treatment plan with the session note

Supports MVP capability 3. The treating therapist can enter an optional treatment plan
when confirming the session note. The client sees it as its own part of the confirmed
record alongside the summary and next-session follow-up.

## Acceptance criteria

- The approved therapist associated with the appointment can record or revise the plan
  through the existing manual note and confirmation flows. The client sees the confirmed
  plan through their existing session note and record link.
- Omitting the new field preserves an existing plan. Explicitly clearing it removes the
  plan while preserving the confirmed note. Changes appear in the existing note history.
- Referral summaries, preparation, drafts, booking listings and other accounts do not
  receive the separate plan. The field receives clinician-entered text only.

## Data

- **Stored:** Optional treatment plan ciphertext on the existing confirmed note.
- **Encrypted:** The client's key and the note's row-specific treatment-plan location.
- **Consent:** The treating clinician confirms the note for the client's own care record.
  Confirmation creates no new recipient permission.
- **Retention:** Clearing or changing the plan replaces its ciphertext. The existing audit
  retains note change timestamps. Account erasure follows confirmed-note removal and key shredding.
- **Access:** The approved session therapist and its client use the existing non-cacheable
  note read and access audit. The therapist is the only writer.
- **Sent outside:** Nothing.
