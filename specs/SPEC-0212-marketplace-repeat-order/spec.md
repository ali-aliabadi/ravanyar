---
id: SPEC-0212
title: Create a fresh draft after a verified marketplace purchase
status: draft
goal: 4
data: identifying
---

# Create a fresh draft after a verified marketplace purchase

Supports capability 6. Buyers can deliberately purchase the same basket again
after a verified payment. Saving the same cart quote remains idempotent.

## Acceptance criteria

- A buyer can open a new private draft from their own verified paid draft.
  Repeating a request returns the same successor draft.
- Each repeat draft has independent checkout and preserves the prior receipt.
- At creation the original products, prices and quantities must still be
  offered. A changed offer asks the buyer to use a current cart.
- Creating the repeat draft never calls the gateway. Payment still requires
  its usual confirmation and eligibility checks.

## Data

- **Stored:** An opaque, keyed repeat draft identifier and a new encrypted
  snapshot of the verified draft. No change to the original order or receipt.
- **Encrypted:** Products, amounts and quantities use the buyer's key and the
  new draft's row-bound associated data.
- **Access:** Only the original authenticated buyer can repeat or read the order.
- **Consent:** The buyer explicitly creates the repeat draft before checkout.
- **Sent outside:** Nothing at draft creation.
- **Retention:** Repeat drafts follow the existing order draft deletion rules.
