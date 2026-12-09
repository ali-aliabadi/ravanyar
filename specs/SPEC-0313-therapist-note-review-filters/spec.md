---
id: SPEC-0313
title: Filter the therapist's session notes by review status
status: draft
goal: 1
data: clinical
---

# Filter the therapist's session notes by review status

The therapist can find drafts awaiting professional confirmation in the session
assistant workflow for MVP capability 1.

## Acceptance criteria

- The session list can show drafts awaiting confirmation, confirmed notes, or
  recent finished appointments that still need a summary.
- An open editor keeps its unsaved text while the therapist changes filters.
- The existing note-opening and confirmation controls keep their behavior.

## Data

- **Stored:** No new data. Filters are local to the open screen.
- **Encrypted:** The list uses only the existing status and appointment times.
- **Consent:** Existing session and draft constraints apply.
- **Retention:** Filter selections and unsaved text leave with the screen.
- **Access:** The signed-in therapist sees their existing scoped list.
- **Sent outside:** Nothing.
