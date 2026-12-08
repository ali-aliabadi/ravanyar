---
id: SPEC-0137
title: Let a workshop attendee opt into a temporary roster name
status: draft
goal: 4
data: identifying
---

A registered attendee can choose a short display name for one workshop and
authorize showing it to that workshop's verified organizer. Participation
and ordinary booking remain independent of the choice.

## Acceptance criteria

- [ ] The attendee actively chooses the name and grants the current notice version.
- [ ] Only the attendee can add, read or remove their own name.
- [ ] The name is marked eligible only while the registration and published
  workshop remain active. Cancelling the seat or withdrawing the workshop
  removes it.
- [ ] Checkout, discovery, calendars and other participants do not get the name.

## Data

- **Stored:** Display name ciphertext, consent version and time for this seat.
- **Encrypted:** The name uses the attendee's key and the seat's field binding.
- **Consent:** Separate from workshop rules. The name can be removed independently.
- **Retention:** Removal of the registration, withdrawal of the event or
  either party's account erasure clears the grant. The organizer window ends
  with the event. The attendee can remove their own saved name afterward.
- **Access:** Reporter-scoped choice. The organizer only obtains it through
  the scoped workshop roster when available.
- **Sent outside:** Nothing.
