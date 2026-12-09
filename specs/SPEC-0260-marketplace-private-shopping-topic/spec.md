---
id: SPEC-0260
title: Remember a shopper's explicitly chosen sponsored-storefront topic
status: draft
goal: 4
data: identifying
---

A client can explicitly save a public product topic for their next
visit to the sponsored storefront. An ordinary filter change stays on
the current page. The client can clear the saved choice.

## Acceptance criteria

- [ ] Opening the store starts from the owner's saved choice when
  one exists. Temporary filtering leaves that choice intact.
- [ ] The owner can replace or delete the saved topic independently.
- [ ] Public listings and sellers receive no buyer profile, reading
  preferences, or clinical data.
- [ ] Existing accounts start with all topics until the owner saves a choice.

## Data

- **Stored:** One optional public product-topic key on the client account.
- **Encrypted:** The account data key seals the key with field-specific associated data.
- **Consent:** Only the explicit save action persists a choice. Clear is available directly on the sponsored storefront.
- **Retention:** Clearing the choice removes its ciphertext. Account erasure removes it and shreds the associated key.
- **Access:** Only the active account owner can open or change this preference. Reads use the existing audit mechanism.
- **Sent outside:** None. The catalog filter only sends the selected public topic to the first-party catalog.
