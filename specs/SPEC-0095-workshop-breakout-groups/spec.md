---
id: SPEC-0095
title: Assign private breakout groups in educational workshops
status: draft
goal: 4
data: identifying
---

An organizer can set a breakout size on a workshop draft. When a client reserves a
seat, the app assigns them to a small numbered group. The attendee sees their own
group in private reservations.

## Acceptance criteria

- [ ] A workshop can leave groups off or set a group size from two to eight within the total capacity.
- [ ] Reservations fill the first group with room. Retrying a reservation preserves its assignment.
- [ ] Cancelling a seat frees its group space. Other attendees stay in their existing groups.
- [ ] The public listing and organizer report disclose no group roster or member assignments.
- [ ] Workshops already created without groups continue to accept ordinary reservations.

## Data

- **Stored:** Optional workshop group size and an optional group number on the existing seat.
- **Encrypted:** Both values are numbers. No name, profile detail or group discussion is recorded.
- **Consent:** The client explicitly reserves a seat under the existing workshop rules.
- **Retention:** The group number is cleared when the client cancels and is removed with the existing reservation on erasure.
- **Access:** Only the attendee sees their own assignment. The organizer sees the configured size.
- **Sent outside:** Nothing.
