---
id: SPEC-0187
title: Show session-note update events in the care timeline
status: draft
goal: 1
data: clinical
---

# Show session-note update events in the care timeline

Supports capabilities 1 and 3. Preserve the note's confirmation event and surface
later therapist saves as separate timeline events for the client.

## Acceptance criteria

- A therapist saving a previously confirmed summary records an update event in
  the same transaction. A first confirmation produces the existing confirmation event.
- The client can filter confirmation and update events independently. Each links
  to the current confirmed note and shows its event time.
- For notes created before this change, preserve the earliest previously recorded
  confirmation time when the next save occurs. Earlier revisions cannot be reconstructed.
- Other accounts see only their own timeline. Erasing the note removes its update events.

## Data

- **Stored:** The note foreign key and previous and new confirmation times for each save.
- **Encrypted:** The note's existing summary and follow-up fields retain client-key
  encryption. Update events contain opaque IDs and timestamps.
- **Access:** The client can read their events through the existing audited timeline.
- **Consent:** Existing therapist confirmation and client record access apply.
- **Retention:** Update events follow session note retention and erasure.
- **Sent outside:** Nothing.
