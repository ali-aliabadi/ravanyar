---
id: SPEC-0124
title: Show the prior follow-up during therapist appointment preparation
status: draft
goal: 1
data: clinical
---

Before a booked appointment the therapist can open the confirmed follow-up
from their immediately preceding appointment with that client.

## Acceptance criteria

- [ ] Only the current approved therapist can open preparation for a booked
  appointment that has yet to finish.
- [ ] The immediately preceding booked session must be finished and confirmed.
  An intervening booking with no follow-up prevents a stale reminder.
- [ ] The panel reads the note on demand. Closing or leaving clears its text.
- [ ] No background notification or external processing contains the note.

## Data

- **Stored:** Nothing new. Read the existing confirmed follow-up.
- **Encrypted:** The text stays sealed in its existing client-key session field.
- **Consent:** The same therapist and client continue their existing care relationship.
- **Retention:** The current confirmed text is read on demand. No copy or cache is created.
- **Access:** Session ownership and current approval are required. The existing clinical
  access log records the read under the note's purpose.
- **Sent outside:** Nothing.
