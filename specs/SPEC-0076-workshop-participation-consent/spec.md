---
id: SPEC-0076
title: Record a separate acknowledgement of workshop participation rules
status: draft
goal: 4
data: identifying
---

A client sees the confidentiality and recording rules before reserving a workshop seat.
Accepting the current version is part of creating or renewing the reservation.

## Acceptance criteria

- [ ] The client can read and decline the workshop rules before booking.
- [ ] New and renewed reservations store the accepted version and timestamp atomically.
- [ ] An outdated or omitted version does not reserve a new seat.
- [ ] Existing reservations still work. The app does not assign retroactive consent.
- [ ] Cancelling keeps the original acknowledgement on the reservation.

## Data

- **Stored:** Rule version and timestamp on the existing private registration record.
- **Encrypted:** No new identifying text, names or clinical data are stored.
- **Consent:** An affirmative choice on the version shown during workshop registration.
- **Retention:** Remains with the registration until the client's account is erased.
- **Access:** The attendee who accepted the rules. Organizers receive no identity or consent roster.
- **Sent outside:** Nothing.
