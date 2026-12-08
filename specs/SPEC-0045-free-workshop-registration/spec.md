---
id: SPEC-0045
title: Reserve and cancel seats for a free workshop
status: draft
goal: 4
data: identifying
---

Clients can reserve a free seat in a published workshop when there is space. They can
review their registrations and cancel before the event. A published workshop with
registrations can be withdrawn, but its schedule stays available as a cancellation record.

## Acceptance criteria

- [ ] Concurrent clients cannot exceed capacity, and a repeated reservation does not use another seat.
- [ ] Only the client who reserved a seat can cancel it. Cancelled seats can be used by another client.
- [ ] A client can see a withdrawal in their own registrations. The organizer cannot republish the withdrawn event with a changed time.
- [ ] The organizer and other clients see no attendee names, identifiers or individual registrations.

## Data

- **Stored:** The workshop ID, opaque client ID, registration time and optional cancellation time.
- **Encrypted:** The feature collects no names, contacts, clinical material or checkout data. Existing account identifiers remain protected.
- **Consent:** The client explicitly chooses to reserve a seat. This does not authorize sharing attendee data or sending notifications.
- **Retention:** Account deletion removes that account's registrations. If an organizer deletes their account, previously enrolled attendees keep a withdrawn event in their list.
- **Access:** Only the client can see their own registration history. Public availability reports seats remaining without individual records.
- **Sent outside:** No attendee data and no payment request are sent outside Ravanyar.
