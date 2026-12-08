---
id: SPEC-0050
title: Record workshop attendance with a private registration code
status: draft
goal: 4
data: identifying
---

During the workshop, a client with an active reservation can open a private check-in code.
The approved organizer can enter a code the attendee supplies to mark that registration
present. The attendee can see their own recorded attendance.

## Acceptance criteria

- [ ] Active attendees can open the same private code during a published workshop.
- [ ] Only the approved organizer can record attendance for that workshop. A mismatched or cancelled seat is rejected.
- [ ] Submitting the same code twice preserves the first recorded attendance time.
- [ ] The organizer sees confirmation without an attendee name or identifier. The client sees only their own status.

## Data

- **Stored:** Attendance time, encrypted registration code and a workshop-scoped keyed code index.
- **Encrypted:** The code uses the participant’s data key and the associated workshop ID. Each participant has one registration per workshop.
- **Consent:** The attendee chooses to open the code and share it with the organizer for check-in.
- **Retention:** The code is valid only during the workshop. Account and registration retention follows the seat record.
- **Access:** Clients can open only their code. An approved organizer can confirm only codes for their own active workshop.
- **Sent outside:** No check-in data goes to an outside provider.
