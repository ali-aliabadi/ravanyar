---
id: SPEC-0164
title: Keep a private shortlist of professional services
status: draft
goal: 4
data: identifying
---

# Keep a private shortlist of professional services

Supports capabilities 7 and 22. Users can privately compare listings before choosing
whether to visit a provider's website.

## Acceptance criteria

- An active client or therapist can explicitly save or remove a published service listing.
- A shortlist stops showing a listing's details if it is unpublished or the listing changes.
  The saved entry can be removed or replaced by saving the updated listing.
- Saving is idempotent for the current listing. The shortlist holds up to 20 entries.
- Administrators and other account holders cannot access the list. Saving does not contact anyone.

## Data

- **Stored:** Opaque listing IDs and the exact listing revision in the owner's shortlist.
- **Encrypted:** The whole list is encrypted before persistence with the owner's data key
  and account-bound associated data. There is no plaintext lookup index.
- **Access:** Only the active account owner. Existing access logging records the purpose
  and account metadata, with no listing identifiers or contents.
- **Consent:** The account owner explicitly saves or removes each item.
- **Retention:** Until the owner removes the item or erases the account.
- **Sent outside:** Nothing. The owner can separately choose to open a public provider site.
