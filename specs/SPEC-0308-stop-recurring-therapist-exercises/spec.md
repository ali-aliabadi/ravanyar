---
id: SPEC-0308
title: Stop upcoming occurrences of a therapist exercise series
status: draft
goal: 2
data: clinical
---

# Stop upcoming occurrences of a therapist exercise series

Supports changing a repeated exercise plan in MVP capability 11. The treating
therapist can stop the pending occurrences of one daily or weekly assignment.

## Acceptance criteria

- The therapist can confirm stopping a series from the same finished session's
  exercise list. Pending occurrences due today or later are withdrawn together.
- Earlier and completed occurrences remain in the history. The same controls
  continue to support single exercises and older assignments created without groups.
- The operation is scoped to the assigning therapist and booking. It serializes
  with completion and individual withdrawal.

## Data

- **Stored:** An opaque series identifier inside each sealed occurrence and a keyed index for looking up that series within its booking.
- **Encrypted:** The identifier, date, text and completion state are sealed using the client's key and the row location.
- **Consent:** The therapist confirms the proposed scope before stopping future occurrences.
- **Retention:** Earlier and completed rows follow the existing lifecycle. Withdrawn pending rows are removed.
- **Access:** The approved treating therapist can manage the group. The booked client keeps the ordinary individual exercise controls.
- **Sent outside:** Nothing. Previously downloaded reminder files belong to the owner's calendar.
