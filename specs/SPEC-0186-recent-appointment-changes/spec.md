---
id: SPEC-0186
title: Surface recent appointment changes in the booking screen
status: draft
goal: 1
data: identifying
---

# Surface recent appointment changes in the booking screen

Supports capability 2. Clients can see when their appointments were cancelled or
moved, with recent changes prominent on the booking screen.

## Acceptance criteria

- Show timestamped changes from the last seven days, latest first. Include the
  original scheduled time and the known actor for a cancellation.
- Appointment history keeps older status records. Active appointments continue to
  display their existing joining and rescheduling actions.
- Only the booking owner receives the history. The response is non-cacheable.

## Data

- **Stored:** No new fields. This reads the existing cancellation or move timestamp.
- **Encrypted:** Existing appointment data protections apply.
- **Access:** Only the client who owns the booking.
- **Consent:** Existing authenticated appointment access applies.
- **Retention:** Changes follow booking retention.
- **Sent outside:** Nothing. The notice appears within the authenticated booking screen.
