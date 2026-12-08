---
id: SPEC-0152
title: Save a private marketplace order draft
status: draft
goal: 4
data: identifying
---

# Save a private marketplace order draft

Source: capability 6, Marketplace & Sponsored Content.

## Requirements

- A client can save a private proposed order from the current priced cart.
  The server recalculates the quote and checks the exact owner-bound revision.
- Retrying a saved quote returns the same draft, even if the cart has
  since changed. A new draft requires a current, fully priced quote.
- The owner can list draft dates, open one to read its fixed titles,
  quantities, prices and subtotal, or delete it.
- A draft does not change the cart, reserve inventory, call a payment provider
  or send a request to a seller.

## Data

- **Stored:** owner ID, opaque draft ID, time, quote digest, and the fixed cart
  snapshot including titles, quantities and pricing.
- **Encrypted:** the snapshot uses the client's data key and draft-specific
  associated data. The deduplication index is a keyed, owner-bound digest.
- **Access:** only the active client who owns the draft. Opening the snapshot
  uses the existing access log and an order-draft purpose. Responses are uncached.
- **Consent:** the client explicitly chooses to keep a private snapshot with
  the reviewed prices. This provides no permission to share or charge.
- **Retention:** until the client deletes the draft or erases their account.
  Account erasure deletes the draft and shreds the encryption key.
- **Sent outside:** none.
