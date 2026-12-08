---
id: SPEC-0062
title: Save a private rating after attending a workshop
status: draft
goal: 4
data: identifying
---

A client whose attendance was recorded can rate their workshop experience after it ends.
The client can reopen, change or remove their rating from the reservation history.

## Acceptance criteria

- [ ] Only the attendee on the completed registration can view, save or remove their score.
- [ ] Valid scores are whole numbers from one to five. There are no comments or public scores.
- [ ] The rating is encrypted under the attendee's data key and erased with their registration.
- [ ] Therapists and administrators cannot read individual ratings or the identity of respondents.

## Data

- **Stored:** An encrypted score on the existing registration. No new names or free text.
- **Encrypted:** The attendee's data key and the workshop UUID as associated data. Each attendee has one row per workshop.
- **Consent:** The client explicitly saves the private score and can remove it at any time.
- **Retention:** Until the attendee removes the rating or erases the account.
- **Access:** Only the attendee who supplied the rating.
- **Sent outside:** Nothing.
