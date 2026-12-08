---
id: SPEC-0074
title: Rate punctuality, booking and professional communication privately
status: draft
goal: 3
data: clinical
---

After a completed session, a client can optionally rate punctuality, booking experience
and professional communication alongside their overall rating. They can change or clear
individual ratings and remove the whole response.

## Acceptance criteria

- [ ] The optional fields each accept a whole number from one to five or an explicit empty value.
- [ ] Original single-score rows remain readable. Updating only the overall score preserves any other ratings already stored.
- [ ] Only the client on the completed booking can read or change the response.
- [ ] All numeric scores are encrypted. There is no public score or message to the therapist.

## Data

- **Stored:** An encrypted payload with the existing overall score and optional process ratings, bound to the booking.
- **Encrypted:** The client's data key and the booking UUID as associated data, using the existing rating field.
- **Consent:** The client saves and can remove the private ratings. They are used only for the client's own view.
- **Retention:** Until the client removes the rating or erases the account.
- **Access:** The client who supplied the ratings. Reads continue to use the session feedback grant.
- **Sent outside:** Nothing.
