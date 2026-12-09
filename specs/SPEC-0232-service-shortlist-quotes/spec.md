---
id: SPEC-0232
title: Record an outside quote and follow-up date for a saved service
status: draft
goal: 4
data: identifying
---

A client or therapist can privately record a price quoted by an outside
provider and a date for their next follow-up on a saved listing.

## Acceptance criteria

- [ ] The owner can enter, update and clear either optional detail.
- [ ] Updates from an older client that only send the status preserve
  the saved details.
- [ ] A revised or withdrawn listing does not expose its old quote or
  follow-up date. Saving the reviewed revision starts fresh.
- [ ] The form explicitly describes an outside quote and private plan.

## Data

- **Stored:** Optional amount and calendar date in the existing private shortlist.
- **Encrypted:** The existing shortlist is sealed with the owner's key.
- **Access:** Only the owner of the saved listing.
- **Consent:** The owner explicitly saves the information to their own shortlist.
- **Sent outside:** None.
- **Retention:** Existing shortlist removal, revision replacement and account deletion apply.
