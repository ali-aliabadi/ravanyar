---
id: SPEC-0338
title: Open exercise assignment from a confirmed session note
status: draft
goal: 1
data: clinical
---

# Open exercise assignment from a confirmed session note

After confirming a session note, the therapist can assign an exercise for that
appointment through the existing form. This connects MVP capabilities 1 and 11.

## Acceptance criteria

- A confirmed note for a finished appointment links to the exercise form for that appointment.
- The form uses only the selected appointment, including when it is outside the recent sessions list. If the appointment cannot be selected, the form never defaults to another client.
- The ordinary exercises tab keeps the recent sessions chooser. Submitting an exercise still requires the therapist to enter instructions or choose a resource.

## Data

- **Stored:** Nothing new. Assignments use the existing exercise storage.
- **Encrypted:** Exercise content continues to be encrypted with the client's key.
- **Consent:** Following the link creates no assignment and shares no note content.
- **Retention:** No saved link or selection. Existing assignment retention applies.
- **Access:** The selected-session lookup requires the same therapist and finished appointment as assignment. It returns the opaque booking ID and appointment time. Existing exercise reads remain audited.
- **Sent outside:** Nothing.
