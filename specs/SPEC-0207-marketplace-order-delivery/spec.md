---
id: SPEC-0207
title: Track delivery of verified marketplace sandbox orders
status: draft
goal: 4
data: identifying
---

# Track delivery of verified marketplace sandbox orders

Supports capability 6. Test the order lifecycle from payment verification to
dispatch and delivery in the app.

## Acceptance criteria

- Administrators can list verified sandbox orders and record dispatch and
  delivery. Pending, failed and reviewed exception payments are ineligible.
- Delivery requires dispatch. Repeated actions preserve the original timestamps.
- The buyer sees the simulated delivery state on the private receipt. Other
  accounts cannot read the buyer's receipt or update its delivery.
- The sandbox workflow uses order IDs and timestamps. It makes no carrier
  request and collects no shipping address.

## Data

- **Stored:** Dispatch and delivery dates on the existing paid test order.
- **Encrypted:** The existing encrypted order and receipt fields still use the
  buyer's key.
- **Access:** Staff see opaque order IDs and timestamps. The buyer owns the
  receipt and order contents.
- **Consent:** The workflow is part of the test order the buyer initiated.
- **Retention:** Existing order erasure applies.
- **Sent outside:** Nothing.
